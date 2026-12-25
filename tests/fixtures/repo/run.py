"""A made-up scoring run, the stand-in for the pipeline of a project."""
import sys

from toy import report
from toy.scoring import ScoringEngine
from toy.validate import Validator


def main(argv):
    validator = Validator()
    engine = ScoringEngine()
    rows = []
    for text in argv:
        if not validator.check(text):
            continue
        rows.append(engine.score(text))
    report.emit(rows)
    return len(rows)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]) == 0)
