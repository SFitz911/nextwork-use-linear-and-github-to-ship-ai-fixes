from textutil import slugify, word_count
def test_slugify():
    assert slugify("Hello World") == "hello-world"
    assert slugify("  Ship it, now!  ") == "ship-it-now"
    assert slugify("a  b") == "a-b"
def test_word_count():
    assert word_count("one two") == 2
    assert word_count("  spaced   out  ") == 2
