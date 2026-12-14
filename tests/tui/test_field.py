from smolscribe.tui.widgets.field import fit


def test_a_long_value_keeps_its_end():
    assert fit("~/Documents/main/templates/transcriptions", 20) == "…ates/transcriptions"
    assert len(fit("~/Documents/main/templates/transcriptions", 20)) == 20
    assert fit("~/Vault", 20) == "~/Vault"
    assert fit("~/Vault", 0) == "~/Vault"
