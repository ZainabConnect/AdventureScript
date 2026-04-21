import sys, argparse
from src.lexer import Lexer, print_tokens, LexerError

def main():
    ap = argparse.ArgumentParser(prog="adventurescript")
    ap.add_argument("input", nargs="?", help="Source .adv file")
    ap.add_argument("-o", "--output", help="Output .avm file")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--interactive", action="store_true")
    args = ap.parse_args()

    if args.interactive:
        print("AdventureScript REPL  (type exit to quit)")
        while True:
            try:
                line = input(">>> ")
                if line.strip() == "exit": break
                print_tokens(Lexer(line).tokenize())
            except LexerError as e:
                print(e)
        return

    if not args.input:
        ap.print_help(); sys.exit(1)

    source = open(args.input).read()
    try:
        tokens = Lexer(source, args.input).tokenize()
        if args.debug:
            print_tokens(tokens)
        print(f"[OK] Lexed {len(tokens)} tokens from {args.input}")
    except LexerError as e:
        print(e); sys.exit(1)

if __name__ == "__main__":
    main()
