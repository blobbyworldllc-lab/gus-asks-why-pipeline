import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"codeart")); sys.path.insert(0,str(ROOT/"topics"))
import autoplan, reserve_bank

def test_safe_icons_missing_payoff():
    d=autoplan.safe_icons({"hook":{"emoji":"🦇"}}, ok=lambda e: True)
    assert d["payoff"]["emoji"] and d["middle"]["emoji"] and "answer" in d["payoff"]

def test_ensure_bat_reserve_missing_payoff():
    spec=[s for s in reserve_bank.seed_specs() if s["reserve_seed"]=="short-bat-echolocation"][0]
    spec["draw"]={"theme":"night","hook":{"emoji":"🦇"}}  # run78 shape
    autoplan.ensure(spec)
    assert spec["draw"]["payoff"]["emoji"] and spec["draw"]["payoff"]["answer"]

def test_reserve_seeds_have_payoff_emoji():
    for s in reserve_bank.seed_specs():
        assert s["draw"]["payoff"]["emoji"] and s["draw"]["middle"]["emoji"]
