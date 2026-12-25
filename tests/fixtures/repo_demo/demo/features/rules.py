"""The rules that make features."""
RULES = ('length', 'words', 'digits')


def rule_names():
    return list(RULES)


def count_rules():
    return len(RULES)
