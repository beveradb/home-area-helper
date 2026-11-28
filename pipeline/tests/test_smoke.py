import hah


def test_version():
    assert hah.__version__.count(".") == 2
