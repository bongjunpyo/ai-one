from pipeline.normalize import norm, split_aliases


def test_bullet_and_case_removed():
    assert norm("• TOEIC") == "toeic"


def test_grade_spacing_ignored():
    assert norm("정보처리 산업기사") == norm("정보처리산업기사")


def test_roman_and_arabic_numerals_converge():
    assert norm("프로그래밍Ⅰ") == norm("프로그래밍I") == norm("프로그래밍1")


def test_roman_values_not_collapsed():
    # 해커톤 실례: 합주실기 II 와 IV 충돌
    assert norm("합주실기 II") != norm("합주실기 IV")
    assert norm("합주실기 IV") == "합주실기4"


def test_leading_latin_kept():
    assert norm("IT활용") == "it활용"


def test_paren_becomes_alias():
    assert split_aliases("토익(TOEIC)") == ("토익", ["toeic"])


def test_unclosed_paren_becomes_alias():
    assert split_aliases("일본어능력시험(JLPT") == ("일본어능력시험", ["jlpt"])


def test_no_paren_no_alias():
    assert split_aliases("정보처리 산업기사") == ("정보처리산업기사", [])


def test_middle_dot_variants_converge():
    assert norm("헤어·메이크업과") == norm("헤어･메이크업과") == norm("헤어・메이크업과")
