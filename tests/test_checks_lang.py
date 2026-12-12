from studio.checks import in_lang


def test_in_lang():
    assert in_lang("김값이 금값", "ko")
    assert not in_lang("海苔の値段", "ko")
    assert in_lang("海苔の値段が上がる", "ja")
    assert not in_lang("김값 のり", "ja")
