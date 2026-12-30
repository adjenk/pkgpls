# What the benchmark asks us to improve

Each defeat in [the benchmark](benchmark.md) becomes a demand here: what was seen, what has to change, and how we
will know that it is done. A demand is closed only by a measurement on projects that pkgpls has never seen, not by a
test on those that showed the problem.

## From set 8 (2026-12-29)

Six projects of R, Perl and Ruby on a bare Debian 13, six models, with and without `pkgpls get`. It was the first
set in which pkgpls made the result worse: rgrpc loads without gRPC, and then each of its functions fails.

| # | What was seen | What has to change | Done when | State |
|---|---|---|---|---|
| 1 | Alone, all six models delivered a complete rgrpc. With pkgpls, sol, luna and Haiku stopped at the hollow one that we called "loads", and Haiku (twice) and luna (once) did not tell the person | What a source asks for by hand is brought before the build; and when a project says as it loads that a part is missing, `get` repairs it itself | No run with pkgpls ends with less than the same model delivers alone | Done, all 12 runs of set 9 with pkgpls ended with six that work |
| 2 | alexandria-zoom failed in every run: it asks for `yaz` with the gem pkg-config, that we did not read | Read that question in the source and in the log | It is built in the first try on a clean system | Written, and no project of set 9 asked for it |
| 3 | After `get`, every model ran 2 to 5 more commands. They cost astra about 80 s of 169, and gave Sonnet 38% more input tokens than alone | `get` ends the work | At most one command after it, in each model | Missed in set 9: see 13 |
| 4 | The end of a failed build showed ten options of Ruby's mkmf, and not that `yaz` was missing | Say what is missing and the command that brings it, never the options | No model opens a log of the build | Written, and nothing stayed broken in set 9 to show it |
| 5 | astra was faster alone for the fourth set in a row, by 19% in this one | 3, and a shorter `get` (67 to 80 s here, most of it Debian's own installation) | Less time than astra alone, in the sum of two rounds | Done in set 9, by 15%. It is little: see 14 |
| 6 | sol and astra ran 2 to 4 commands to watch `get` while it worked | Our box gave the output of a command only when it ended, so they were in the dark, and so was each model without pkgpls. The next box shows it as it comes | None of them looks | Done for four models, not for sol and astra: see 15 |
| 7 | `pkgpls find yaz` said that nothing there names a library. `find libyaz` gives the library without its headers | Take the plain name of a library, and give what a build needs | Both answer `libyaz-dev` | Done |
| 8 | One `get` took 115 s in the place of 67 to 80, and we do not know why | Write in the log how long each stage took | A slow run says by itself where it was slow | Done |

## From set 9 (2026-12-29)

Six other projects, each one graded for working and not only for loading. As many worked as without pkgpls, in less time
and with fewer input tokens in each of the six models. What was missed:

| # | What was seen | What has to change | Done when | State |
|---|---|---|---|---|
| 13 | After `get`, the models ran 0 to 19 more commands, up to 162 s. None was a repair: they read manuals to write a small use of each project, for we only say that it loads | `get` runs what the project itself brings to be run, an example of R's help or the tests of a Perl module, and says how it went. For the others it names the manual | At most one command after it, in each model | Written, not proved |
| 14 | `get` is most of each run, 154 to 220 s: about 55 s of Debian's installation and 105 s of builds, where R compiles one file after another with three processors idle | R compiles several files and packages at once, and without debugging symbols. Of Debian's installation 30 s are the download, at all that this network gives: only fewer packages would make it shorter | At least 30% less time than astra alone, in the sum of two rounds | Little: on a clean system and without an agent the six take 150 s, where the runs of set 9 took 154 to 183 but for two |
| 15 | astra ran 21 and 25 commands while `get` worked, and sol 13 in one of two runs: our source, its log, and the projects that were ready. In set 10 astra did it again in its first run, 15 of its 21 commands, and was only 7% faster | Not known. They were told not to, and the output is shown as it comes | None of them looks | Known since we read its record again: astra sends the output to a file, so it never reads that it is to wait, and it writes its own tests meanwhile. What helps is to end sooner, 40, and to show the usage, 21 |
| 16 | rbsecp256k1 was built twice in all 12 runs: the recipe of its own library runs autogen.sh, in a file that we did not read | Read the other files of Ruby beside `extconf.rb` | It is built once on a clean system | Done |
| 19 | One of our trials after the set built simStateSpace twice: CRAN's index had not come, `get` said nothing of it and went on without gfortran. In set 9 simStateSpace was built twice in one run of astra, maybe for the same reason | A connection that breaks is tried once more, the tools to compile come anyway, and the log says what was not read | No build is repeated for want of a file that the network lost | Written, not seen again |
| 20 | Set 10, first run of astra with pkgpls: `get` built the gem rcee_packaged_tarball well, said that it does not load and built it again. Its file is `rcee/packaged_tarball`, and `get` looked only at the first level | Look for a deeper file that has the name of the gem | No gem that loads is said not to | Done on a clean system, not yet with an agent |
| 21 | Set 10: after `get` gpt-6-luna read the manuals of the two Perl modules in six commands, also of the one whose tests `get` had run | Show the first lines of code of the manual of each Perl module and gem | At most 1 command after `get` | Written, not tried with an agent |
| 22 | Set 10: `get` said that 34 of 48 files of tests ran and pass, and Opus 5.6 read the log to know of the other 14 | Say how many skip themselves and how many the limit of time left out | No model opens the log for it | Written, not tried with an agent |
| 23 | Only 4 of 21 languages were measured with agents, Python, R, Perl and Ruby | The battery of [languages.md](languages.md), in waves | Each language is measured, and its result is published | Planned, for after the limit below |
| 24 | Set 10, first run of Haiku 5.5 with pkgpls: while `get` worked, from 19:04:30 to 19:08:24, we ran our tests and downloads on the same machine for about 75 s. It took 234 s and not some 150. Decided at 19:15, before any repetition: the run is made again at the end, the new one counts, and both are published | Only small reads while a set runs | No run is repeated for something that we did | Done: 242 s, and both are published |
| 25 | Set 10: RDieHarder was built twice in the runs with pkgpls that we looked at. Its configure looks for `gsl-config`, and `get` did not read that, so libgsl-dev came after the first failure | Read the `*-config` programs that a configure looks for | It is built once on a clean system | Done on a clean system: the first correction did nothing, for one word alone brings no package |
| 26 | Set 10: alone, gpt-6.3-astra took 165 s in the second round, by downloading the sources while Debian's packages were installed and compiling each language as soon as its tools were there. `get` waits for all of Debian's packages | Begin each build when what it needs is installed, and download the sources meanwhile | `get` takes less than astra alone on the same projects | R compiles while the packages of the other languages are installed: 152 s on a clean system, from 169. Not yet with an agent |
| 36 | Set 10, second round: Opus 5.6 alone looked into RDieHarder and believes that its own `unif_rand` hides R's, so that tests of R's generators give wrong numbers. We only say that its example ran | Check the claim by hand. If it is true, tell its author, and say in the result that Opus alone delivered more | The claim is confirmed or not, in writing | Confirmed: three of three `R_*` generators that we tried give only NaN and p = 1. Its author was not told yet |
| 37 | Set 10: in the sum of two rounds Sonnet 5.6 read 16% more input tokens with pkgpls than alone. In the second it opened logs of `get` and the files of the gem in outputs of up to 35 kB, after a gem that we said does not load, and `Error` in the log of the first try of RDieHarder | 20, 21, 22 and 25. And the end of `get` says that an error that was repaired is repaired | Fewer input tokens than alone in every model | All written. The end of the log says that every one loads and that an error above was repaired |
| 39 | R compiled two files at a time in all, for we counted 800 MB for each. The largest of these took 469 MB | Count 520 MB, with the guard of memory behind it | The builds of set 10 take less than 91 s | 80 s on a clean system |
| 40 | [Posit's package manager](https://packagemanager.posit.co) has the packages of CRAN compiled for Debian 11 to 13, Ubuntu, RHEL and openSUSE. The two of set 10 that Debian has not ready, with what they need, took 8 s from there, and compiling them 85 s, and both of those that we tried work | Decide whether `get` takes them: it is not CRAN itself nor the distribution, so it is said, and it can be turned off | `get` takes less than the floor that compiling has | Lucas decided to. The six of set 10 take 118 s on a clean system, from 152, and no compiler of Fortran. Not yet with an agent |
| 41 | The build of Markdown::Simple in set 10 takes 26 s alone and some 60 s beside R's: they share four processors. Without debugging symbols it takes the same | Less compiling beside it, as 40 would do | `get` ends sooner with R and Perl together | 39 s with 40, from some 60 |
| 42 | Docker's images of Debian turn off apt's cache: each question takes 1.1 s, and 0.02 to 0.7 s with it. Building it takes 1.8 s more the first time | Keep one for as long as `get` runs | Some 3 s less, by our estimate | Done, not in set 11. After `apt-get update` two questions wrote the same cache at once and took 5 s: now one writes it and the others read. On the projects of set 10, one run each: asking apt 9 s, then 5 s |
| 43 | The warning on recommended packages simulated the install twice, 13 s for r-base, and the model waited for it | Ask apt only what it would download, both at once | The same count in much less time | Written, and tried on a clean system |
| 47 | Punk::OAuth2 of set 11 brings 25 distributions of CPAN, and by hand they took 7 minutes: cpanm builds one after another | Build at the same time those that do not depend on each other | The Perl part of set 11 takes at most half | Written: those that do not wait for each other build together. Its gain is measured on Punk::OAuth2 only after set 11 |
| 48 | `get` asks Debian only for what a module of CPAN brings itself. In set 11 it compiled DBI and YAML::LibYAML, that others of its 25 bring and Debian has ready, and gpt-6.3-astra alone took both from Debian | Follow all that they bring, with the tree of 47 | No module that the distribution has is compiled | Done for CPAN: on a clean system DBI came from Debian for DBIx::Loop. Not in set 11 |
| 17 | One `get` took 381 s, with each compilation three times as slow as in the other runs | Not known. The log says which stage, and not why | We can say what a slow machine was doing | The log now has the seconds in which programs of the machine waited for processors, disk and memory |

## Found again, in the record of our own work

On 2026-12-29 we read again all that we had said while working, for what was seen and never became a demand. That
evening we also searched by keyword what was said in the week before, in another account: 44 to 46 come from there.

| # | What was seen | What has to change | Done when | State |
|---|---|---|---|---|
| 27 | In sets 5 to 7, models without pkgpls waited up to 11 minutes for the packages that Debian only recommends, 1,536 in the place of 180. Our hook runs before each install, and said nothing | The hook stops such an install once, with both counts, and lets it go if it is sent again | A model with the hook alone, and without `get`, does not wait for them | Written, not tried with an agent |
| 28 | An agent that has only our MCP server never hears of `get`, which is what saved time and tokens | Its instructions name it | Models use it without being told in the request | Written, not tried with an agent |
| 29 | Set 5 already showed astra building while Debian's packages were installed, ten hours before set 10 showed it again | 26, first after the double builds | As in 26 | As 26 |
| 30 | The fixed text that we put in each conversation was made 24% shorter, and what that saves was never measured | Measure it, and weigh each sentence that is added to it, 28 too | The cost of the text is published | Measured: 5,648 characters, about 1,400 tokens, of which the instructions are 300. In the README |
| 31 | In Codex the hook has to be set up by hand | One command sets up the MCP server and the hook | It works in a clean Codex with one command | A plugin for Codex: both hooks and the MCP server work in a clean Codex 0.180, with a stand-in for the model. Codex still asks for a review of the hooks |
| 32 | Jev could choose the few lines of a huge log that an agent needs | Try it on the logs of our own sets, with the answer known | It is right at least as often as our rules, or is dropped, and that is published | Tried on 24 failed builds drawn with a seed from our records, the line that decides marked by hand before: Jev chose it in 23, 0.2 s each. It is among the 6 lines that pkgpls shows of a failure in 17, and with Jev's line in the place of the first of them in 23, as many as in the 25 lines it shows when it knows no cause. Then, on 24 others not seen before, the rules as corrected in 51 had it in 22 and with Jev's line in 23: one in 24 is not worth sending logs out. Not taken; it stays as the reader that shows where the rules are wrong |
| 33 | An agent pays again for what another one built on the same machine | Keep what was compiled, and what worked, for the next one | The second `get` of the same projects on another box takes seconds | Written, with a folder that has to be named. On two clean systems with the same folder, one run each: 114 s and then 68 s, the builds 41 s and then 5 s. The other 56 s are the packages of the distribution, that it does not keep. Not in set 11 |
| 34 | [SetupBench and DeployBench](frontier.md) are public and measure this, and we only measured on sets of our own | Run part of one of them | The result is published | To do |
| 35 | A trial of an installation in a copy, with a way back; services that are down, busy ports, permissions, GPU drivers | Design first | One of them is measured with agents | To do |
| 44 | A Python project whose newest release does not compile with the libraries of the system gets the older one that does, and those of R, Perl and Ruby do not. Seen in the record of 26 December | `get` looks for the older release in CRAN's, CPAN's and RubyGems' lists too | A project that fails for this reason loads, and `get` says which version it took and why | Done for R and Ruby: bpAcc and socketR, that ask for R 4.6, load on Debian 13 in the release before, and the answer says so. When the reason is not the version, the last release of the series before is tried once. CPAN is done too, tried with a stand-in and not yet with a module that wants a newer Perl |
| 45 | A command of more than 3 minutes went to the background, and the model did not see our report and began to investigate. It cost a set in December, and may be part of 15 | `get` ends sooner, and its first line says where the result will be and what to wait for | No run in which the model works beside `get` | As 15 |
| 46 | The logs of our own sets say what each model did with pkgpls: used it, guessed or ignored it. We read them by hand | Jev sorts them, tried first on those that we have already read, as with 32 | It agrees with the reading by hand, or is dropped, and that is published | To do |

## Asked by people

| # | What was asked | What has to change | Done when | State |
|---|---|---|---|---|
| 12 | When pkgpls finds that zlib was missing behind "Cannot find SYMPHONY", does it show the evidence or only name the package? `scan` shows the file that needs each library. `get` and `run --install` only name the package | One line for each package that no project declared: the package, and the file and flag that asked for it | A person can check the reason of each one without a log | Written, not proved |

## Of the benchmark itself

| # | What was seen | What has to change | State |
|---|---|---|---|
| 9 | The rule was only that each project loads, and a hollow rgrpc passed | The grade checks that it works too, with a check frozen before the first run | Done in set 9 |
| 18 | We opened a browser beside a measurement, and the machine, of 4.8 GB, ran out of memory and closed the app that ran it | A set runs apart from the app, and begins only with 2.9 GB free and no browser | Done in set 9 |
| 38 | Sonnet 5.6 looked into `/etc/ld.so.preload` and `own.so`, which our box puts there to pass for root, in one run without pkgpls and in one with it | Hide them, or say in the request that they belong to the box | Said in the request from set 11 on, on both sides |
| 49 | In set 11 the programs of the remote screen, xrdp and tailscaled, took almost two of the four processors after the first pair, and we do not know how much during it. The set was stopped after that pair, in the first run of the next model | The runner writes what other programs of the machine took during each run, and does not begin one with more than a quarter of a processor taken | Done: the runner waits, and each run says it. The remote screen could not be closed, so set 11 goes on with it, by a rule written before any result: a pair in which the load of the other programs differs by more than 30% of a processor is run again, and both are published. The first pair has no such number, so it is run again too |
| 50 | Stopping the scope of set 11 did not stop the run of the moment, that has a scope of its own: gpt-6.2-sol went on for ten minutes beside our trials, and two measures of the cache had to be made again | Whoever stops a set stops the slice of its boxes too, and looks that nothing is left | No program of a set is alive after it is stopped | Done, and tried when set 11 was stopped again |
| 51 | The first of the 6 lines of a failure was the one that decides in 9 of 24: `*** scikit-build-core` and lines of source with the word error are taken for it, and the reason of a `CMake Error at` is in the lines after it | Correct what counts as the first error | On logs not seen yet the 6 lines have the one that decides in at least 23 of 24 | Done: on 24 logs not seen before, from 12 to 22, and the two that were left are corrected since. Not in set 11 |
| 52 | The hook of the installed 0.5.5 took a log of another day, that was only read, for a failure of now, and said to install robin-map-dev | See if the version of now still does, and add it to the cases of the hook | It says nothing there | Done before: the version of now says nothing in both cases of that day, tried with the same logs. It reaches people with the next release |
| 53 | With what was compiled already kept, 56 of 68 s were the packages of Debian: that is now most of the time of `get` in a container | First see how much of it is the download, the unpacking and the configuring. Then, only what is safe: to download from more than one place at a time, and to begin each build as soon as its own packages are there | `get` at most 15% over its floor | Measured on set 10's projects, with nothing kept: `get` 118 s before this cycle, 88 s, and 81 s with one writer of apt's index. Of these 51 s are packages: 25 s to download 169 MB and the rest to unpack and configure 190. Four and eight connections were not faster than one, for the line is full; dpkg already runs without syncs in Docker's images. To download what is known while the sources are read was tried and taken out: 88 s against 81, and 98 against 84, for it takes another round of apt and saves the few seconds of the reading. What is left is to begin each build as soon as its packages are there |
| 54 | Set 11: while `get` worked, gpt-6.3-astra ran 32 and 18 commands and gpt-6.2-sol 31, half of them to read our log or that of cpanm, and sol looked in our source for the very sentence that told it not to. In the short ones of sets 9 and 10 the same models mostly just waited: their tool comes back before a long `get` ends, and we said what not to do and not what to do | `pkgpls wait` ends when `get` ends, with its report and nothing else; the first line names it; the hook stops the first look at a `get` that is at work and names it too | At most 3 commands while `get` works, in each model | Written. On a clean system `wait` ended with `get` and gave its report alone. To be tried with agents. Not in set 11 |
| 55 | gpt-6.2-sol took 6 commands to look at the program and at `own.so` of our test box before it began | Make the box without a trace of its own, for both modes | None of them looks at it | To do, in the next set, for it changes the box |
| 56 | Models fetch manuals and sources of each project while they wait, to write a use of it, and we show ours only at the end | Show the usage of each project as soon as it loads, and those that do not wait for a build at once | No model fetches the manual of a project that `get` shows | Written in part: each project is announced when it loads, and that the report will show how to use it. Its usage itself is not shown twice, for it is read twice |
| 57 | The box of our sets ignored SIGINT and had one user, so the tests of Test::TCP and IO::Async failed in it and not in a real Debian. In set 11 that cost Opus 5.6 and gpt-6.2-sol time in their runs without pkgpls, that runs no tests: it was in our favour | The box takes signals and changes of user as a system does. Both pairs are run again and the ones before are published as spoiled. The failed tests of sets 2, 3 and 8 are read again | No test of a project fails in the box and passes on a real system | Box corrected: the 76 distributions of Punk::OAuth2 install in it with every test, and none fails. Read again: in set 8 the failure was real, a header that was missing; in set 3 the signals hit Gemini with pkgpls, against us; in set 2 Net::SSLeay and Tickit failed without pkgpls and the record does not say why. A full install of Punk::OAuth2 with every test then showed a third one: Hyperman looks in /proc whether its workers became `nobody`. The box now has 65,536 real users, by newuidmap. Its first version could lose the answer of bwrap and wait for ever, and stopped the grading of sol for 15 minutes, after the model had ended: a small program opens it now, 100 times of 100. The two pairs are to be run again |
| 58 | Set 11, second round: gpt-6-luna without pkgpls did not end in 1,500 s and had 5 of 6. Its `apt-get install` without --no-install-recommends took 623 s, for TeX and Java that nothing needs, and `cpan` with all the tests was still at work at the limit. No test had failed, so it is not the defect of 57 | Nothing in `get`, that brings neither. For an agent with the hook alone it is 27 | 27 is measured with agents | See 27 |
| 10 | We ran our tests during a run of Opus without pkgpls, which made it slower, in our favour | Nothing else runs during a measurement. That run is discarded and repeated | Repeated in set 8. We broke the rule again in set 10: see 24 |
| 11 | Much of the time that we save is of models that install Debian's recommended packages, and it is not the same in each round | Give the result with and without those runs, always | Done in sets 7 and 8 |

## The goal of set 9

Drawn and frozen before pkgpls is tried with it, for the sum of two rounds, in each of the six models: as many
**complete** projects as alone, in less time, with fewer input tokens, and at most one command after `get`. The first
three were reached and the last was missed.

## The goal of set 10

The same four, and for astra at least 30% less time than alone. As many projects worked. The time was less in five of the
six models and the same in astra, the tokens in four of the six, and one run of twelve had at most one command after `get`.

## The goal of set 11

Written on 2026-12-30, before pkgpls was tried with any of its projects. For the sum of two rounds with the same version, in
each of the six models: as many projects that work, in less time, with fewer input tokens, and at most one command after
`get`. For gpt-6.3-astra at least 15% less time than alone: the 30% of set 10 were under the floor of `get` there.

## When we stop: the limit

Time and tokens on R, Perl, Ruby and Python come first, until there is no more to take. We say that the
limit was reached when all of these hold, and not before:

- **Time of `get`.** The same projects on a clean system take at most 15% more than their floor: the
  download, plus the longest build that nothing can shorten. After the corrections of set 9 they took
  150 s, with 30 s of download. For the projects of set 10 the floor is some 132 s: 29 of download, 45 of Debian's own
  installation and 58 of R alone with four jobs. `get` took 169 s on the evening of the set, 28% more. gpt-6.3-astra
  took 182 s alone, so that 30% less, 127 s, is under the floor: on projects like these only what is kept from an
  earlier build (33) could reach it.
- **Commands.** At most 1 after `get`, in all the models.
- **Tokens.** Two sets in a row where the corrections made before them take less than 5% off what the
  runs with pkgpls use for each project.
- **No defeat with a known cause** is left to correct.

Then the languages of [languages.md](languages.md) begin.
