"""The command line of the demo."""
import sys

from demo.pipeline.runner import run_pipeline


def main(argv):
    results = [run_pipeline(arg) for arg in argv]
    return len(results)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
