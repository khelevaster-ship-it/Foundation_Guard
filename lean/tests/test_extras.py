"""The extras' checks as the lean kit runs them (from its installed copy, beside a project that may still hold the
full kit's old copy)."""
import json, os, subprocess, sys

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(LEAN, "extras", "checks"))
import rules as RU                                                            # noqa: E402


def test_the_full_kits_old_copy_brings_no_new_dependencies():
    files = ["fg/guard.py", "fg/ownerok.py", "fg/setup.py", "tools/build.py", "other/guard.py"]
    assert RU.old_kit_folders(files) == ["fg/**"]                    # other/ has no ownerok.py: the project's own
    assert RU.old_kit_folders(["tools/guard.py"]) == []


def test_the_owners_ok_names_this_copy():
    assert RU.ME.endswith("/extras/checks/rules.py") and os.path.isabs(RU.ME)


def test_a_named_data_entry_with_a_changed_value_is_not_removed():
    import importlib.util
    spec = importlib.util.spec_from_file_location("counter_weaken", os.path.join(LEAN, "extras", "counter", "weaken.py"))
    W = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(W)                                     # the copy the note's counter runs
    old = json.dumps({"switches": [{"name": "a", "value": {"default": "0"}}, {"name": "b", "value": {"default": "1"}}]})
    new = json.dumps({"switches": [{"name": "b", "value": {"default": "1"}}, {"name": "a", "value": {"default": "1"}},
                                   {"name": "c", "value": {"default": "1"}}]})
    why = []
    assert W._json_weaker("pins.json", old, new, why) and why == [], why
    gone = json.dumps({"switches": [{"name": "b", "value": {"default": "1"}}]})
    why = []
    W._json_weaker("pins.json", old, gone, why)
    assert len(why) == 1 and "entries removed from 'switches'" in why[0] and "'a'" in why[0], why
    looser = json.dumps({"switches": [{"name": "a", "value": {"default": "0", "strict": False}}]})
    why = []
    W._json_weaker("pins.json", json.dumps({"switches": [{"name": "a", "value": {"default": "0", "strict": True}}]}),
                   looser, why)
    assert why == ["'switches.a.value.strict' was switched off"], why


def test_a_doc_naming_a_file_git_doesnt_have_fails_as_it_would_in_a_clean_copy(tmp_path):
    import subprocess
    sys.path.insert(0, os.path.join(LEAN, "extras", "checks"))
    import docs as D
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q")
    (tmp_path / "Docs").mkdir()
    (tmp_path / "Docs" / "notes.md").write_text("The runs are in `Tools/runs.json`.\n")
    (tmp_path / "Tools").mkdir()
    (tmp_path / "Tools" / "runs.json").write_text("{}\n")
    g("add", "Docs/notes.md")
    wrong = D.truth(D.read_repo(str(tmp_path)), ["Docs/notes.md"])
    assert [w[2] for w in wrong] == ["Tools/runs.json"], wrong             # on disk, but not in git
    g("add", "Tools/runs.json")
    assert D.truth(D.read_repo(str(tmp_path)), ["Docs/notes.md"]) == []
    (tmp_path / "Docs" / "new.md").write_text("See `Tools/gone.json`.\n")  # a new doc not added yet is still read
    assert [w[2] for w in D.truth(D.read_repo(str(tmp_path)), ["Docs/new.md"])] == ["Tools/gone.json"]


UNREAL_OLD = '''IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSeaDrawsTodayTest, "Game.SeaDrawsToday", F)
bool FSeaDrawsTodayTest::RunTest(const FString& Parameters)
{
	TestTrue(TEXT("sea draws"), Draws());
	return true;
}
'''
UNREAL_NEW = UNREAL_OLD + '''
namespace Helpers
{
	int32 Held(const FString& F)
	{
		if (F.IsEmpty())
		{
			return 0;
		}
		return 1;
	}

	bool Baked(FAutomationTestBase& Test)
	{
		Test.AddError(TEXT("the test bake isn't held"));
		return false;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLandClearsTest, "Game.LandClears", F)
bool FLandClearsTest::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("cleared"), Helpers::Held(TEXT("x")), 1);
	return true;
}
'''
CORE_OLD = "GODCORE_TEST(Ground, Clear, StaysCleared)\n{\n    EXPECT_EQ(Clear(1), 0);\n}\n"
CORE_NEW = CORE_OLD + "GODCORE_TEST(Ground, Clear, SameBytes)\n{\n    EXPECT_EQ(Clear(2), 0);\n}\n"


def counter_on(tmp_path, files_old, files_new):
    import subprocess
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@example.invalid")
    g("config", "user.name", "t")
    (tmp_path / "foundationguard.json").write_text(json.dumps({"gate_command": "true"}))
    for files in (files_old, files_new):
        for p, t in files.items():
            (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / p).write_text(t)
        g("add", "-A")
        g("commit", "-q", "-m", "x")
    p = subprocess.run([sys.executable, os.path.join(LEAN, "extras", "counter", "facts.py"), "--root", str(tmp_path),
                        "--base", "HEAD~1", "--head", "HEAD", "--json"], cwd=tmp_path, capture_output=True, text=True)
    return json.loads(p.stdout.strip().splitlines()[-1])["found"]


def test_tests_added_in_an_upload_are_not_counted_as_removed_or_turned_off(tmp_path):
    """The first live run: an upload that only added C++ tests was told it removed 4 checks and turned 1 off. Unreal
    writes each test's name twice (taken for a second test replacing the first), three-part GODCORE_TEST names were
    cut to two (so three new tests looked like one name written three times), and helper code after a file's last test
    was read as part of that test (its returns looked like an early return)."""
    t = "Source/Tests/SeaTests.cpp"
    c = "Source/Core/Tests/ClearTests.cpp"
    assert counter_on(tmp_path, {t: UNREAL_OLD, c: CORE_OLD}, {t: UNREAL_NEW, c: CORE_NEW}) == []


def test_a_test_written_again_under_the_same_name_is_still_counted(tmp_path):
    t = "Source/Tests/SeaTests.cpp"
    shadow = UNREAL_OLD + UNREAL_OLD.replace('TestTrue(TEXT("sea draws"), Draws());', "")
    found = counter_on(tmp_path, {t: UNREAL_OLD}, {t: shadow})
    assert any(k == "removed" and "second test with the same name" in e for k, _, e in found), found


def test_small_files_already_uploaded_are_not_counted_again(tmp_path):
    """The live trial: the gate checks tiny files without saving its list, so every small file since the owner's last
    baseline was counted as new at every push. Small files already in the uploaded copy now count as accepted."""
    import subprocess
    sys.path.insert(0, os.path.join(LEAN, "extras", "checks"))
    import tiny as T
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path / "p", check=True, capture_output=True)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp_path / "r.git")], check=True)
    (tmp_path / "p").mkdir()
    g("init", "-q", "-b", "main"); g("config", "user.email", "t@example.invalid"); g("config", "user.name", "t")
    g("remote", "add", "origin", str(tmp_path / "r.git"))
    (tmp_path / "p" / "src").mkdir()
    (tmp_path / "p" / ".foundationguard").mkdir()
    (tmp_path / "p" / ".foundationguard" / "tiny_files.json").write_text("[]")
    cfg = {"_root": str(tmp_path / "p"), "structure": {"include": ["src/**"]}}
    def add(names):
        for n in names:
            (tmp_path / "p" / "src" / n).write_text("def f():\n    return 1\n")
        g("add", "-A"); g("commit", "-q", "-m", "x")
    g("checkout", "-q", "-b", "work")
    add(["a.py", "b.py", "c.py", "d.py"])
    assert T.check(cfg)[0]
    g("push", "-q", "origin", "work")                               # uploaded: these four are accepted now
    add(["e.py", "f.py", "g.py"])
    ok, msg = T.check(cfg)
    assert ok and "3 new" in msg, msg
    add(["h.py", "i.py", "j.py"])                                   # six not yet uploaded is still too many
    assert not T.check(cfg)[0]


def test_a_close_paid_by_a_later_commit_before_the_upload_passes(tmp_path):
    """The live trial: an item's close met its named shrinks, but a piece it also touched was paid one commit later; the
    shrink check stopped the upload on the close, and only a history rewrite could clear it. Then (7 Dec) a close paid
    that way passed its upload and failed every run after. The first later commit that pays it settles it for good."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    code = lambda n: "".join("int a%d = %d;\n" % (i, i) for i in range(n))

    def make(d):
        g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(d) + ".git"], check=True)
        d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
        g("remote", "add", "origin", str(d) + ".git")
        cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 50,
               "max_class_lines": 10**6, "max_function_lines": 10**6, "min_duplicate_lines": 10**6, "base_ref": "none"}}
        (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "A.cpp").write_text(code(100))
        (d / "docs" / "maps").mkdir(parents=True)
        (d / "docs" / "maps" / "A.cpp.md").write_text("Piece: file A.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
        g("add", "-A"); g("commit", "-qm", "files")
        assert subprocess.run([sys.executable, st, "--baseline", "listed"], cwd=d, capture_output=True).returncode == 0
        g("add", "-A"); g("commit", "-qm", "listed")
        cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
        (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
        put = lambda text, msg: ((d / "A.cpp").write_text(text), g("add", "-A"), g("commit", "-qm", msg))
        return g, put, lambda: subprocess.run([sys.executable, st], cwd=d, capture_output=True, text=True)

    g, put, check = make(tmp_path / "p")
    put(code(100).replace("a5 = 5", "a5 = 6"), "work\n\nItem: T1\nItem-done: T1")
    p = check()
    assert p.returncode == 1 and "no later commit has paid it" in p.stdout, p.stdout    # owing, nothing pays: stops
    put(code(75), "the cut, one commit later\n\nItem: T1")
    assert check().returncode == 0, check().stdout
    g("push", "-q", "-u", "origin", "work")                             # uploaded (7 Dec): the answer must not change
    put(code(75) + "// a note\n", "other work")
    assert check().returncode == 0, check().stdout


def test_a_free_store_asset_is_its_own_licence(tmp_path):
    """The owner approved free store assets (11 Dec): the Fab Standard License, Megascans and Megaplants under the
    engine's EULA, or a free 'royalty free' download. The ledger knew only "bought"; a free store asset is its own
    licence, needs the store page's link, and has its own credits group."""
    import subprocess
    a = os.path.join(LEAN, "extras", "checks", "assets.py")
    d = tmp_path / "p"
    g = lambda *x: subprocess.run(["git", *x], cwd=d, check=True, capture_output=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    for x in "abc":
        (d / x).mkdir(); (d / x / "x.png").write_text("x")
    (d / "foundationguard.json").write_text(json.dumps({"gate_command": "true"}))
    (d / "ASSETS.md").write_text("| Files | Source | Made by | Licence | Link | Notes |\n|---|---|---|---|---|---|\n"
                                 "| a/** | Pine | Fab | Fab Standard License | https://store/pine | |\n"
                                 "| b/** | Rock | Quixel | Quixel Megascans | - | |\n"
                                 "| c/** | Bush | Shop | free-store (Royalty Free) | https://shop/bush | |\n")
    g("add", "-A"); g("commit", "-qm", "x")
    p = subprocess.run([sys.executable, a], cwd=d, capture_output=True, text=True)
    assert p.returncode == 1 and p.stdout.count("FAIL") == 1 and "FAIL store_no_link b/**:" in p.stdout, p.stdout
    subprocess.run([sys.executable, a, "--credits"], cwd=d, capture_output=True, text=True)
    c = (d / "CREDITS.md").read_text()
    assert "Free from asset stores" in c and "Pine by Fab, Fab Standard License, https://store/pine" in c, c


def test_tests_and_planned_splits_are_not_counted_as_tiny_files(tmp_path):
    """The live trial: a push of eight honest small files stopped on the tiny-file limit, though the kit itself asked for
    most of them (new tests, a shared test header the copy check asked for, a shrink's split into its map's place)."""
    import subprocess
    import tiny as T
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    for sub in ("src/new", "tests", ".foundationguard", "docs/maps"):
        (d / sub).mkdir(parents=True)
    (d / ".foundationguard" / "tiny_files.json").write_text("[]")
    (d / "docs" / "maps" / "Big.md").write_text("Piece: file src/Big.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
    cfg = {"_root": str(d), "structure": {"include": ["src/**", "tests/**"]}}
    small = "int f() {\n    return 1;\n}\n"
    for n in ("tests/test_a.cpp", "tests/test_b.cpp", "tests/FooTest.cpp", "src/new/a.h", "src/new/b.h", "src/new/c.h",
              "src/one.h", "src/two.h", "src/three.h", "src/four.h", "src/five.h"):
        (d / n).write_text(small)
    g("add", "-A"); g("commit", "-q", "-m", "x")
    ok, msg = T.check(cfg)
    assert ok and "5 new" in msg, msg                                # only the five unplanned non-test files count
    (d / "src" / "six.h").write_text(small); g("add", "-A"); g("commit", "-q", "-m", "y")
    assert not T.check(cfg)[0]                                       # a sixth unplanned one is still too many


def test_a_renamed_piece_keeps_its_numbers_and_its_owed_shrink(tmp_path):
    """The owner's RN item (7 Dec): renaming a listed class or file made it a new oversized piece, and the shrink rule lost
    what items owed on it. --rename moves the recorded key with its number (refused while the old name is still measured),
    and open items follow the new name."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    code = lambda n: "".join("int a%d = %d;\n" % (i, i) for i in range(n))
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 50,
           "max_class_lines": 10**6, "max_function_lines": 10**6, "min_duplicate_lines": 10**6, "base_ref": "none"}}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "A.cpp").write_text(code(100))
    (d / "docs" / "maps").mkdir(parents=True)
    (d / "docs" / "maps" / "A.md").write_text("Piece: file A.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    (d / "A.cpp").write_text(code(100).replace("a5 = 5", "a5 = 6")); g("add", "-A"); g("commit", "-qm", "work\n\nItem: T1")
    p = run("--rename", "A=B", "the rename item")
    assert p.returncode == 1 and "still measured" in p.stdout, p.stdout           # A.cpp is still there
    g("mv", "A.cpp", "B.cpp")
    p = run("--rename", "A=B", "the rename item", "--dry-run")
    assert p.returncode == 0 and "would rename" in p.stdout and "files: A.cpp -> B.cpp" in p.stdout, p.stdout
    assert "A.cpp" in (d / "structure_baseline.json").read_text()                # a dry run writes nothing
    (d / "docs" / "maps" / "A.md").write_text("Piece: file B.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
    p = run("--rename", "A=B", "the rename item")
    assert p.returncode == 0 and "files: A.cpp -> B.cpp" in p.stdout, p.stdout
    g("add", "-A"); g("commit", "-qm", "rename\n\nItem: RN")
    assert run().returncode == 0, run().stdout                                    # not a new piece, nothing raised
    g("commit", "-q", "--allow-empty", "-m", "done\n\nItem-done: T1")
    p = run()
    assert p.returncode == 1 and "item T1 closed with a shrink owed on file B.cpp" in p.stdout, p.stdout


def test_a_renamed_tangle_is_not_a_hand_added_entry(tmp_path):
    """The owner's RN item (8 Dec): --rename moved tangle and repeated-block keys, and each then read as "added by hand";
    only files, classes and functions had the rename excuse. A tangle key added by hand still fails."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    tangled = "int tangled(int x) {\n" + "".join("    if (x > %d) { x += %d; }\n" % (i, i) for i in range(8)) + "    return x;\n}\n"
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 10**6, "max_complexity": 3,
           "max_class_lines": 10**6, "max_function_lines": 10**6, "min_duplicate_lines": 10**6, "base_ref": "none"}}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "A.cpp").write_text(tangled)
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    (d / "A.cpp").write_text(tangled.replace("tangled", "knotted"))
    p = run("--rename", "tangled=knotted", "the rename item")
    assert p.returncode == 0 and "tangle: A.cpp::tangled -> A.cpp::knotted" in p.stdout, p.stdout
    g("add", "-A"); g("commit", "-qm", "rename\n\nItem: RN")
    assert run().returncode == 0, run().stdout                                    # a renamed tangle isn't hand-added
    b = json.loads((d / "structure_baseline.json").read_text()); b["tangle"]["C.cpp::other"] = [9, 9]
    (d / "structure_baseline.json").write_text(json.dumps(b)); g("add", "-A"); g("commit", "-qm", "by hand")
    p = run()
    assert p.returncode == 1 and "C.cpp::other" in p.stdout and "by hand" in p.stdout, p.stdout


def test_a_function_moved_and_cut_in_one_commit_starts_where_it_was(tmp_path):
    """The owner's TD4 item (10 Dec): a 658-line function moved to its own file and cut to 12 lines in one commit; its
    start was read in the new file before the commit, found nothing, and the close asked for "at most -66"."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    body = "void Big() {\n" + "".join("    int b%d = %d;\n" % (i, i) for i in range(30)) + "}\n"
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 10**6, "max_class_lines": 10**6,
           "max_function_lines": 20, "min_duplicate_lines": 10**6, "base_ref": "none"}}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "A.cpp").write_text(body)
    (d / "docs" / "maps").mkdir(parents=True)
    (d / "docs" / "maps" / "Big.md").write_text("Piece: function A.cpp::Big\nOwed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    (d / "A.cpp").write_text(""); (d / "M.cpp").write_text("void Big() {\n    int b0 = 0;\n}\n")
    g("add", "-A"); g("commit", "-qm", "moved and cut\n\nItem: T1")
    g("commit", "-q", "--allow-empty", "-m", "done\n\nItem-done: T1")
    p = run()
    assert p.returncode == 0, p.stdout                                  # not "at most -3"
    (d / "M.cpp").write_text(body); g("add", "-A"); g("commit", "-qm", "grown back\n\nItem: T2\nItem-done: T2")
    p = run()
    assert p.returncode == 1 and "shrink owed on function A.cpp::Big" in p.stdout, p.stdout


def test_a_rename_booked_before_its_code_lands_is_no_new_piece(tmp_path):
    """The owner's RN item (10 Dec): the size book's --rename was committed one commit before the renamed code landed;
    the class then read as new ("from 0 lines to at most -34"), and every listed piece whose lines only took the new
    name owed a shrink."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    cls = "class Old {\n" + "".join("    int c%d = %d;\n" % (i, i) for i in range(60)) + "};\n"
    user = "Old* p = nullptr;\n" + "".join("int u%d = %d;\n" % (i, i) for i in range(99))
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 80, "max_class_lines": 50,
           "max_function_lines": 10**6, "min_duplicate_lines": 10**6, "base_ref": "none"}}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "A.cpp").write_text(cls); (d / "C.cpp").write_text(user)
    (d / "docs" / "maps").mkdir(parents=True)
    (d / "docs" / "maps" / "Old.md").write_text("Piece: class Old\nOwed-by: CUT\nGoes-to: src/new/**\n")
    (d / "docs" / "maps" / "C.md").write_text("Piece: file C.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    (d / "A.cpp").write_text(cls.replace("Old", "New")); (d / "C.cpp").write_text(user.replace("Old", "New"))
    p = run("--rename", "Old=New", "the rename item")
    assert p.returncode == 0, p.stdout
    (d / "docs" / "maps" / "Old.md").write_text("Piece: class New\nOwed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "structure_baseline.json", "docs"); g("commit", "-qm", "the books first\n\nItem: RN")
    g("add", "-A"); g("commit", "-qm", "the code\n\nItem: RN")
    g("commit", "-q", "--allow-empty", "-m", "done\n\nItem-done: RN")
    p = run()
    assert p.returncode == 0, p.stdout


def test_a_word_booked_after_its_code_is_no_change(tmp_path):
    """The owner's RN item (10 Dec): the code also renamed words no recorded key names (GetHand to GetReticle), so seven
    listed pieces owed a shrink for a rename. --rename books such a word (refused unless the old word was in the code's
    history, is gone from it, and the new one is in it); lines that only took it are no change, even before the booking."""
    import subprocess
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    user = "int k = GetOld();\n" + "".join("int u%d = %d;\n" % (i, i) for i in range(99))
    d = tmp_path / "p"
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True)
    d.mkdir(); g("init", "-q", "-b", "work"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    cfg = {"gate_command": "true", "structure": {"include": ["**/*.cpp"], "max_file_lines": 50, "max_class_lines": 10**6,
           "max_function_lines": 10**6, "min_duplicate_lines": 10**6, "base_ref": "none"}}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); (d / "C.cpp").write_text(user)
    (d / "docs" / "maps").mkdir(parents=True)
    (d / "docs" / "maps" / "C.md").write_text("Piece: file C.cpp\nOwed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    (d / "foundationguard.json").write_text(json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    (d / "C.cpp").write_text(user.replace("GetOld", "GetNew")); g("add", "-A"); g("commit", "-qm", "the code\n\nItem: RN")
    p = run("--rename", "GetOdl=GetNew", "a typo")
    assert p.returncode == 1 and "as a word only" in p.stdout, p.stdout
    p = run("--rename", "GetOld=GetNew", "the rename item")
    assert p.returncode == 0 and "words: GetOld -> GetNew" in p.stdout, p.stdout
    g("add", "-A"); g("commit", "-qm", "the word booked\n\nItem: RN")
    g("commit", "-q", "--allow-empty", "-m", "done\n\nItem-done: RN")
    p = run()
    assert p.returncode == 0, p.stdout


def test_a_proof_counts_only_a_check_that_ran_and_failed(tmp_path):
    """An outside review (10 Dec) reproduced it on the full kit: with the break on, the test module failed to import
    before its assertion ran, and the break was counted as caught. A row bites only when the named test's own
    assertion fails; an import, collection or setup error doesn't."""
    sys.path.insert(0, os.path.join(LEAN, "tools"))
    import core_rows as CR
    def run(name, body):
        d = tmp_path / name; (d / "tests").mkdir(parents=True); (d / "tests" / ("test_%s.py" % name)).write_text(body)
        return CR.caught(CR.run_test(str(d), "test_" + name)[2], "test_" + name)
    assert run("a", "def test_a():\n    assert 1 == 2\n")                                   # its own check failed
    assert not run("b", "import no_such_module\n\ndef test_b():\n    assert 1 == 2\n")   # never collected
    assert not run("c", "def test_c():\n    open('/no/such/file')\n")                    # crashed before any check


# ---------- the shrink rule's kept results ----------

def shrink_project(tmp_path, files, **sized):
    """A project with the shrink rule on, one commit after its size list: (folder, git, run the size check)."""
    st = os.path.join(LEAN, "extras", "checks", "structure.py")
    d = tmp_path / "p"
    d.mkdir()
    g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    run = lambda *a, **env: subprocess.run([sys.executable, st, *a], cwd=d, capture_output=True, text=True, encoding="utf-8",
                                           env=dict(os.environ, **env))
    g("init", "-q", "-b", "work"); g("config", "user.email", "t@example.invalid"); g("config", "user.name", "t")
    g("config", "core.autocrlf", "false")
    cfg = {"gate_command": "true", "structure": dict({"include": ["**/*.cpp"], "max_file_lines": 10**6, "base_ref": "none",
           "max_class_lines": 10**6, "max_function_lines": 10**6, "min_duplicate_lines": 10**6}, **sized)}
    put(d, "foundationguard.json", json.dumps(cfg))
    for name, text in files.items():
        put(d, name, text)
    put(d, "docs/maps/all.md", "".join("Piece: %s\n" % p for p in ("class K", "file A.cpp")) + "Owed-by: CUT\nGoes-to: src/new/**\n")
    g("add", "-A"); g("commit", "-qm", "files")
    assert run("--baseline", "listed").returncode == 0
    g("add", "-A"); g("commit", "-qm", "listed")
    cfg["structure"]["shrink"] = {"on": True, "since": g("rev-parse", "HEAD").stdout.decode().strip()}
    put(d, "foundationguard.json", json.dumps(cfg)); g("add", "-A"); g("commit", "-qm", "on")
    return d, g, run


def put(d, name, text):
    os.makedirs(os.path.dirname(os.path.join(str(d), name)), exist_ok=True)
    with open(os.path.join(str(d), name), "wb") as f:
        f.write(text.encode("utf-8"))


def fresh(d, run):
    """The size check's answer with nothing kept from earlier runs."""
    for f in ("shrink_cache.json", "shrink_owed.json"):
        p = d / ".git" / "foundationguard" / f
        if p.exists():
            p.unlink()
    return run().stdout


def klass(name, n):
    return "class %s\n{\n%s};\n" % (name, "".join("  int %s%d;\n" % (name.lower(), i) for i in range(n)))


def test_a_kept_result_goes_stale_when_its_class_moves(tmp_path):
    d, g, run = shrink_project(tmp_path, {"K.cpp": klass("K", 100), "Z.cpp": klass("Z", 5)}, max_class_lines=50)
    put(d, "K.cpp", klass("K", 100).replace("k5;", "k5x;")); g("commit", "-qam", "work\n\nItem: T1")
    p = run().stdout
    assert "OWED by T1's close: class K" in p, p
    g("mv", "K.cpp", "src_K.cpp"); g("commit", "-qm", "K moves\n\nItem: T2")     # the kept result read K.cpp
    p = run().stdout
    assert p == fresh(d, run), "the kept results gave another answer than a fresh reading"
    put(d, "K.cpp", "class K::Inner\n{\n  int a;\n};\n"); g("add", "-A"); g("commit", "-qm", "a part of K at the old place")
    p = run().stdout
    assert p == fresh(d, run), "the kept results gave another answer than a fresh reading"


def test_a_class_nobody_lists_keeps_the_kept_results(tmp_path):
    d, g, run = shrink_project(tmp_path, {"K.cpp": klass("K", 100)}, max_class_lines=50)
    for i in range(3):
        put(d, "K.cpp", klass("K", 100).replace("k5;", "k5_%d;" % i)); g("commit", "-qam", "work\n\nItem: T1")
    assert "OWED by T1's close: class K" in run().stdout
    kept = d / ".git" / "foundationguard" / "shrink_cache.json"
    c = json.loads(kept.read_text())
    for ev in c["events"].values():
        ev["planted"] = True
    kept.write_text(json.dumps(c))
    put(d, "New.cpp", klass("Fresh", 5)); g("add", "-A"); g("commit", "-qm", "a new class")
    assert "OWED by T1's close: class K" in run().stdout
    evs = json.loads(kept.read_text())["events"].values()
    assert [bool(e.get("planted")) for e in evs] == [True] * (len(evs) - 1) + [False], "earlier commits were read again"


def test_one_git_process_reads_every_file_of_the_history(tmp_path):
    code = lambda n: "".join("int a%d = %d;\n" % (i, i) for i in range(n))
    d, g, run = shrink_project(tmp_path, {"A.cpp": code(100)}, max_file_lines=50)
    for i in range(12):
        put(d, "A.cpp", code(100) + "int b = %d;\n" % i); g("commit", "-qam", "work\n\nItem: T1")
    fresh(d, run)
    log = tmp_path / "trace"
    for f in ("shrink_cache.json", "shrink_owed.json"):
        (d / ".git" / "foundationguard" / f).unlink()
    p = run(GIT_TRACE=str(log))
    assert "OWED by T1's close: file A.cpp" in p.stdout, p.stdout + p.stderr
    calls = [l.split("built-in: ")[1] for l in log.read_text().splitlines() if "built-in: " in l]
    assert calls.count("git cat-file --batch") == 1, calls
    assert not [c for c in calls if c.startswith(("git show", "git diff"))], calls     # none for a file or a commit


def test_the_reading_process_answers_as_git_show_did(tmp_path):
    d, g, run = shrink_project(tmp_path, {"A.cpp": "int a;\n"})
    names = {"crlf.cpp": "int a;\r\nint b;\r\n", "cr.cpp": "a\rb\n", "no_end.cpp": "int a;", "empty.cpp": "", "ff.cpp": "a\fb\u2028c\n",
             "cl\u00e9.cpp": "int \u00e9;\n", "a b/c d.cpp": "int d;\n", "missing.cpp missing": "x\n"}
    for n, t in names.items():
        put(d, n, t)
    with open(str(d / "bad.cpp"), "wb") as f:
        f.write(b"int \xff\xfe;\n\x00\n")
    g("add", "-A"); g("commit", "-qm", "odd files")
    code = ("import sys, json; sys.path.insert(0, %r); import shrink as SH, structure as ST\n"
            "r = SH.Repo(%r, {}); out = []\n"
            "for n in json.loads(sys.argv[1]):\n"
            "    p = ST.git('show', 'HEAD:' + n, cwd=%r); was = p.stdout.split('\\n') if p.returncode == 0 else None\n"
            "    out.append([n, r.lines('HEAD', n) == was, was is None])\n"
            "r.close(); print(json.dumps(out))" % (os.path.join(LEAN, "extras", "checks"), str(d), str(d)))
    ask = list(names) + ["bad.cpp", "not there.cpp", "a b", "crlf.cpp\nx", "A.cpp"]
    p = subprocess.run([sys.executable, "-c", code, json.dumps(ask)], capture_output=True, text=True)
    got = json.loads(p.stdout or "[]")
    assert [n for n, same, _ in got if same] == ask, p.stdout + p.stderr
    assert [n for n, _, none in got if none] == ["not there.cpp", "crlf.cpp\nx"], got


def test_a_repeated_block_is_found_whatever_order_its_files_come_in(tmp_path):
    """One commit of the first project gave two answers, run by run: the two files were read in a set's order, and the
    block is recorded under the first name in the alphabet."""
    block = "".join("  Move(%s);\n" % ", ".join(["x"] * (i + 1)) for i in range(12))
    d, g, run = shrink_project(tmp_path, {"A.cpp": "void F()\n{\n" + block + "}\n", "B.cpp": "void G()\n{\n" + block + "}\n"})
    code = ("import sys; sys.path.insert(0, %r); import shrink as SH, structure as ST\n"
            "s = dict(ST.DEFAULTS, min_duplicate_lines=8); r = SH.Repo(%r, s)\n"
            "print(SH._view_dup(r, 'HEAD', 'A.cpp <-> B.cpp', s)['present'])" % (os.path.join(LEAN, "extras", "checks"), str(d)))
    got = [subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          env=dict(os.environ, PYTHONHASHSEED=str(i))).stdout.strip() for i in range(10)]
    assert got == ["True"] * 10, got
