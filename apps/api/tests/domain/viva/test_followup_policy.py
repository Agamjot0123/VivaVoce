from app.domain.viva.clock import follow_up_allowed


def test_vague_with_70s_left():
    assert follow_up_allowed("vague", 0, 70)


def test_vague_with_50s_left():
    assert not follow_up_allowed("vague", 0, 50)


def test_fifth_vague_gets_none():
    assert follow_up_allowed("vague", 3, 300)
    assert not follow_up_allowed("vague", 4, 300)


def test_only_vague():
    assert not follow_up_allowed("specific", 0, 300)
    assert not follow_up_allowed("wrong", 0, 300)
