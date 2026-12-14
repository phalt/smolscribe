from smolscribe.tui.widgets.field import keep_end


def test_a_long_value_keeps_its_end():
    assert keep_end("~/Documents/main/templates/transcriptions", 20) == "…ates/transcriptions"
    assert len(keep_end("~/Documents/main/templates/transcriptions", 20)) == 20
    assert keep_end("~/Vault", 20) == "~/Vault"
    assert keep_end("~/Vault", 0) == "~/Vault"
