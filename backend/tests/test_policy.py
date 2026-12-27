import pytest
import yaml
from pydantic import ValidationError

from app.agent import collect_middleware
from app.policy import DEFAULT_POLICY_PATH, compile_all, load_policy


def test_default_policy_loads():
    assert load_policy().toggles.pii is True


def test_unknown_key_fails_loudly(tmp_path):
    raw = yaml.safe_load(DEFAULT_POLICY_PATH.read_text(encoding="utf-8"))
    raw["toggles"]["pii_redaction"] = True            # typo / unknown key
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_policy(bad)


def test_broken_yaml_gives_clear_error(tmp_path):
    broken = tmp_path / "broken.yaml"
    broken.write_text("toggles: [unclosed", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid YAML"):
        load_policy(broken)


def test_bad_regex_is_reported():
    with pytest.raises(ValueError, match="Bad regex"):
        compile_all(["(unclosed"])


def test_every_pattern_in_the_policy_compiles():
    # building the middleware compiles every regex in policy.yaml
    assert len(collect_middleware(load_policy())) >= 1