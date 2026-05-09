"""
AdventureScript Compiler - Main CLI Entry Point
================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Usage:
    python compiler.py input.adv                    # compile + run
    python compiler.py input.adv -o output/game.avm # compile to file
    python compiler.py input.adv --debug            # show all IR stages
    python compiler.py --interactive                 # REPL mode

This ties together all 6 compiler phases:
    Lexer → Parser → Semantic → IR → Optimizer → CodeGen → AVM
"""

import sys
import os
import argparse

# ── Phase imports ────────────────────────────────────────────────────
from src.lexer        import Lexer,           print_tokens,    LexerError
from src.parser       import Parser,                           ParseError
from src.ast_nodes    import print_ast
from src.semantic     import SemanticAnalyzer
from src.ir_generator import TACGenerator,    print_tac
from src.optimizer    import Optimizer,        print_optimized
from src.codegen      import CodeGenerator,    print_bytecode
from src.avm          import AVM


# ─────────────────────────────────────────────────────────────────────
# PIPELINE
# ─────────────────────────────────────────────────────────────────────

def compile_source(source: str, filename: str, debug: bool):
    """
    Run the full compilation pipeline on source text.
    Returns the final bytecode list, or None on error.
    """

    # ── Phase 1: Lexical Analysis ────────────────────────────────────
    print(f"\n[1/6] Lexical Analysis...")
    try:
        lexer  = Lexer(source, filename)
        tokens = lexer.tokenize()
    except LexerError as e:
        print(e)
        return None

    if debug:
        print_tokens(tokens)

    print(f"      {len(tokens)} tokens produced.")

    # ── Phase 2: Syntax Analysis ─────────────────────────────────────
    print(f"[2/6] Syntax Analysis...")
    try:
        parser = Parser(tokens)
        ast    = parser.parse()
    except ParseError as e:
        print(e)
        return None

    if debug:
        print("\n--- Abstract Syntax Tree ---")
        print_ast(ast)

    print(f"      AST built successfully.")

    # ── Phase 3: Semantic Analysis ───────────────────────────────────
    print(f"[3/6] Semantic Analysis...")
    sa    = SemanticAnalyzer()
    table = sa.analyze(ast)

    if debug:
        table.print_table()

    if sa.errors:
        print(f"\n  {len(sa.errors)} semantic error(s) found:")
        sa.print_errors()
        return None

    print(f"      Symbol table built. No semantic errors.")

    # ── Phase 4: IR Generation ───────────────────────────────────────
    print(f"[4/6] IR Generation (TAC)...")
    gen = TACGenerator()
    tac = gen.generate(ast)

    if debug:
        print_tac(tac)

    print(f"      {len(tac)} TAC instructions generated.")

    # ── Phase 5: Optimization ────────────────────────────────────────
    print(f"[5/6] Optimization...")
    opt       = Optimizer(tac)
    optimized = opt.optimize()

    if debug:
        print_optimized(tac, optimized, opt.fold_count, opt.dead_count)

    print(f"      {opt.fold_count} constants folded, "
          f"{opt.dead_count} dead instructions removed.")

    # ── Phase 6: Code Generation ─────────────────────────────────────
    print(f"[6/6] Code Generation...")
    cg       = CodeGenerator()
    bytecode = cg.generate(optimized)

    if debug:
        print_bytecode(bytecode)

    print(f"      {len(bytecode)} bytecode instructions generated.")

    return bytecode, cg


# ─────────────────────────────────────────────────────────────────────
# REPL MODE
# ─────────────────────────────────────────────────────────────────────

def run_repl():
    """Interactive REPL for testing AdventureScript snippets."""
    print("""
╔══════════════════════════════════════════════╗
║   AdventureScript REPL  (type 'exit' to quit) ║
╚══════════════════════════════════════════════╝
Tip: Enter multi-line programs. Type END on its own line to compile & run.
""")
    while True:
        lines = []
        print("--- Enter AdventureScript (blank line + END to run) ---")
        while True:
            try:
                line = input("... " if lines else ">>> ")
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                return
            if line.strip() == "exit":
                print("Goodbye!")
                return
            if line.strip() == "RUN" and lines:
                break
            lines.append(line)

        source = "\n".join(lines)
        result = compile_source(source, "<repl>", debug=True)
        if result:
            bytecode, cg = result
            print("\n--- Running ---")
            avm = AVM()
            avm.load_bytecode(bytecode)
            avm.run()


# ─────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(
        prog="adventurescript",
        description="AdventureScript Compiler & VM  —  8-Bit Adventure Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python compiler.py tests/test1_basic_room.adv --debug
  python compiler.py tests/test5_full_game.adv -o output/game.avm
  python compiler.py --interactive
"""
    )
    ap.add_argument("input",       nargs="?",          help="Source .adv file")
    ap.add_argument("-o","--output",                    help="Output .avm bytecode file")
    ap.add_argument("--debug",     action="store_true", help="Show all intermediate representations")
    ap.add_argument("--run",       action="store_true", help="Run the game after compiling (default if no -o)")
    ap.add_argument("--interactive", action="store_true", help="Launch REPL mode")
    args = ap.parse_args()

    # ── REPL mode ────────────────────────────────────────────────────
    if args.interactive:
        run_repl()
        return

    # ── Require input file ────────────────────────────────────────────
    if not args.input:
        ap.print_help()
        sys.exit(1)

    if not os.path.exists(args.input):
        print(f"[Error] File not found: {args.input}")
        sys.exit(1)

    if not args.input.endswith(".adv"):
        print(f"[Warning] Expected a .adv file, got: {args.input}")

    # ── Read source ──────────────────────────────────────────────────
    with open(args.input, "r") as f:
        source = f.read()

    print(f"\nAdventureScript Compiler")
    print(f"Compiling: {args.input}")
    print("─" * 40)

    # ── Compile ──────────────────────────────────────────────────────
    result = compile_source(source, args.input, debug=args.debug)
    if result is None:
        print("\n[✗] Compilation failed.")
        sys.exit(1)

    bytecode, cg = result
    print("\n[✓] Compilation successful!")
    print("─" * 40)

    # ── Write .avm if requested ──────────────────────────────────────
    if args.output:
        os.makedirs(os.path.dirname(args.output) if os.path.dirname(args.output) else ".", exist_ok=True)
        cg.write(args.output)

    # ── Run the game (default behaviour when no -o flag) ─────────────
    if args.run or not args.output:
        print("\nStarting game...\n")
        avm = AVM()
        avm.load_bytecode(bytecode)
        avm.run()


if __name__ == "__main__":
    main()