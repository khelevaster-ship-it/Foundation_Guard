"""The extras' checks as the lean kit runs them (from its installed copy, beside a project that may still hold the
full kit's old copy)."""
import json, os, sys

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
