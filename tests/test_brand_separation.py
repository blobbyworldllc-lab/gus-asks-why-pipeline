"""Brand separation: Gus crosspost only to Gus channels, never Blobby/Ledger/other brands."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shorts"))
import crosspost

def test_gus_channels_allowed():
    assert crosspost.is_gus_channel("Gus Asks Why")
    assert crosspost.is_gus_channel("@gusaskswhy")
    assert crosspost.is_gus_channel("gus asks why")

def test_other_brands_excluded():
    assert not crosspost.is_gus_channel("Blobby World Official")
    assert not crosspost.is_gus_channel("BLOBBYWORLDOFFICIAL")
    assert not crosspost.is_gus_channel("Unseen Ledger HQ")
    assert not crosspost.is_gus_channel("Pip's Christmas Countdown")

def test_unknown_channel_fails_closed():
    assert not crosspost.is_gus_channel("Some Random Page")
    assert not crosspost.is_gus_channel("")
    assert not crosspost.is_gus_channel(None)

def test_buffer_token_fallback_keeps_brand_safety():
    # BUFFER_GUS_TOKEN alone was not set (audit run #28); historical names must be tried,
    # while channel-level allowlist keeps other brands safe.
    for k in ("BUFFER_GUS_TOKEN", "BUFFER_ACCOUNT_1_TOKEN", "BUFFER_ACCOUNT_2_TOKEN"):
        assert k in crosspost.BUFFER_KEYS
    assert "blobby" in crosspost.BRAND_EXCLUDE
    sec = {"BUFFER_ACCOUNT_2_TOKEN": "t2", "BUFFER_GUS_TOKEN": "t1",
           "BUFFER_NEW_TOKEN": "t3", "BUFFER_DUP_TOKEN": "t1", "OTHER": "x"}
    assert crosspost.buffer_tokens(sec) == [("BUFFER_GUS_TOKEN", "t1"),
                                            ("BUFFER_ACCOUNT_2_TOKEN", "t2"),
                                            ("BUFFER_NEW_TOKEN", "t3")]
    assert crosspost.buffer_tokens({}) == []
