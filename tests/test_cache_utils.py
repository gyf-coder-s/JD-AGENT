import time

from app.utils.cache_utils import (
    build_cache_key,
    build_text_hash,
    clear_cache,
    clear_expired_cache,
    get_cache_value,
    set_cache_value,
)


def setup_function() -> None:
    clear_cache()


def test_build_text_hash_is_stable_for_same_input() -> None:
    assert build_text_hash("alpha", "beta") == build_text_hash("alpha", "beta")


def test_build_cache_key_changes_when_input_changes() -> None:
    first_key = build_cache_key("jd_analysis", "one")
    second_key = build_cache_key("jd_analysis", "two")

    assert first_key != second_key


def test_cache_value_expires_after_ttl() -> None:
    key = build_cache_key("resume_analysis", "sample")
    set_cache_value(key, {"ok": True}, ttl_seconds=1)

    assert get_cache_value(key) == {"ok": True}
    time.sleep(1.1)
    assert get_cache_value(key) is None


def test_clear_expired_cache_removes_expired_entries() -> None:
    key = build_cache_key("structured_profile", "sample")
    set_cache_value(key, {"ok": True}, ttl_seconds=1)

    time.sleep(1.1)
    clear_expired_cache()

    assert get_cache_value(key) is None
