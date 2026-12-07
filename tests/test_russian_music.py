from pipeline.russian_music import includes_russian_artist


def test_known_russian_vocal_acts_and_credits():
    assert includes_russian_artist("Кино = Кино")
    assert includes_russian_artist("KINO")
    assert includes_russian_artist("Григорий Лепс, Александр Розенбаум")
    assert includes_russian_artist("Гио Пика & Кравц", ["Гио Пика", "Кравц"])


def test_does_not_infer_language_from_cyrillic_or_guest():
    assert not includes_russian_artist("Пётр Ильич Чайковский")
    assert not includes_russian_artist("Молчат Дома")
    assert not includes_russian_artist("Foreign Artist Featuring Борис Гребенщиков")
    assert not includes_russian_artist("Кино / foreign credit", ["Foreign Artist"])
