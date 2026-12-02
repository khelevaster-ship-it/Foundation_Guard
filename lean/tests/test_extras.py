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
