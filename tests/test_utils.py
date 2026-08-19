from app.utils import make_invite_code, parse_provider_input, parse_provider_list


def test_parses_bot_username():
    parsed = parse_provider_input("@example_vpn_bot")
    assert parsed and parsed.kind == "bot"
    assert parsed.value == "@example_vpn_bot"


def test_preserves_telegram_referral_parameter():
    value = "https://t.me/example_bot?start=ref_42"
    parsed = parse_provider_input(value)
    assert parsed and parsed.kind == "telegram_link"
    assert parsed.value == value


def test_parses_subscription_protocol():
    parsed = parse_provider_input("vless://uuid@example.org:443")
    assert parsed and parsed.kind == "subscription"


def test_rejects_plain_text_and_javascript():
    assert parse_provider_input("just some text") is None
    assert parse_provider_input("javascript:alert(1)") is None


def test_parses_bulleted_provider_list():
    parsed = parse_provider_list("- @example_vpn_bot\n2. https://example.org/ref")
    assert parsed and [item.kind for item in parsed] == ["bot", "referral_link"]


def test_rejects_list_when_one_line_is_invalid():
    assert parse_provider_list("@example_vpn_bot\nnot a link") is None


def test_invite_codes_are_start_payload_safe():
    code = make_invite_code()
    assert code.isalnum()
    assert len(code) <= 64
