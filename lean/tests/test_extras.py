"""The extras' checks as the lean kit runs them (from its installed copy, beside a project that may still hold the
full kit's old copy)."""
import os, sys

LEAN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(LEAN, "extras", "checks"))
import rules as RU                                                            # noqa: E402


def test_the_full_kits_old_copy_brings_no_new_dependencies():
    files = ["fg/guard.py", "fg/ownerok.py", "fg/setup.py", "tools/build.py", "other/guard.py"]
    assert RU.old_kit_folders(files) == ["fg/**"]                    # other/ has no ownerok.py: the project's own
    assert RU.old_kit_folders(["tools/guard.py"]) == []


def test_the_owners_ok_names_this_copy():
    assert RU.ME.endswith("/extras/checks/rules.py") and os.path.isabs(RU.ME)
