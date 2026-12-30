from pkgpls.data import left_out, small

HERE = "\n".join(
    "\t".join(line)
    for line in (
        ("libtext-hunspell-perl", "ii ", "perl", "perl, libhunspell-1.7-0 (>= 1.7)", "", ""),
        ("libhunspell-1.7-0", "ii ", "libs", "libc6", "hunspell-en-us | hunspell-dictionary", ""),
        ("libcurl4-openssl-dev", "ii ", "libdevel", "libcurl4t64 (= 8), libx:any", "", ""),
        ("libcurl4t64", "ii ", "universe/libs", "", "ca-certificates, proj-bin", ""),
        ("r-cran-rsvg", "ii ", "gnu-r", "r-base-core", "r-cran-knitr", ""),
        ("r-base-core", "ii ", "gnu-r", "", "r-recommended", ""),
    )
)
SHOWN = "\n\n".join(
    f"Package: {name}\nArchitecture: {processor}"
    for name, processor in (
        ("hunspell-en-us", "all"),
        ("ca-certificates", "all"),
        ("proj-bin", "amd64"),
    )
)


def asker(here, asked=None):
    def ask(command):
        if asked is not None:
            asked.append(list(command))
        return here if command[0] == "dpkg-query" else SHOWN

    return ask


def test_the_data_of_a_library_is_named_and_its_programs_are_not():
    said = left_out(["libtext-hunspell-perl", "libcurl4-openssl-dev", "gone"], asker(HERE))
    assert said == {"hunspell-en-us": "libhunspell-1.7-0", "ca-certificates": "libcurl4t64"}


def test_another_that_does_the_same_is_enough():
    portuguese = "\nhunspell-pt-br\tii \ttext\t\t\thunspell-dictionary, hunspell-dictionary-pt"
    assert left_out(["libtext-hunspell-perl"], asker(HERE + portuguese)) == {}


def test_what_a_module_of_the_language_recommends_is_not_asked_about():
    asked = []
    assert left_out(["r-cran-rsvg"], asker(HERE, asked)) == {}
    assert len(asked) == 1


def test_a_system_without_dpkg_has_nothing_to_say():
    assert left_out(["perl-Text-Hunspell"], lambda command: "") == {}


def test_what_is_small_is_known_by_its_download():
    shown = "Package: hunspell-en-us\nSize: 280206\n\nPackage: proj-data\nSize: 700000000\n"
    assert small(["hunspell-en-us", "proj-data", "gone"], lambda command: shown) == [
        "hunspell-en-us"
    ]
    assert small([], lambda command: shown) == []
