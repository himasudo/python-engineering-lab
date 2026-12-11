import argparse
from . import accepts, message

def main() -> None:
    parser = argparse.ArgumentParser(description=message())
    parser.add_argument('version')
    parser.add_argument('constraint')
    args = parser.parse_args()
    print(accepts(args.version, args.constraint))

if __name__ == '__main__':
    main()
