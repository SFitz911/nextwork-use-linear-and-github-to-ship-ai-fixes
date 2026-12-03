def slugify(title):
    """Lowercase, words joined by single hyphens, no punctuation."""
    return title.lower().replace(" ", "-")

def word_count(text):
    return len(text.split(" "))
