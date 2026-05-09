"""
AdventureScript Compiler - Phase 5: Optimization
=================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Applies two classic optimizations to the TAC instruction list:

  1. Constant Folding
     ─────────────────
     Evaluates expressions whose operands are known constants at
     compile time, replacing the COMPARE instruction with a direct
     ASSIGN of the result (true/false/number).

     BEFORE:  t0 = 0 == false       <- both operands are literals
     AFTER:   t0 = false            <- computed at compile time

  2. Dead Code Elimination
     ──────────────────────
     Removes instructions that can never be reached at runtime:
     • An unconditional GOTO followed by more code before the next
       label means that code is unreachable.
     • IF_FALSE <const-true>  →  the branch is never taken → remove it.
     • IF_FALSE <const-false> →  always taken → replace with GOTO.

Compiler Phase : 5 of 6 — Optimization
Input          : List[TACInstruction]   (from Phase 4)
Output         : List[TACInstruction]   (optimized)
"""

from typing import List, Optional
from src.ir_generator import TACInstruction


# ─────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────

def _is_literal(val: Optional[str]) -> bool:
    """True if the value is a compile-time constant."""
    if val is None:
        return False
    if val in ("true", "false"):
        return True
    try:
        int(val)
        return True
    except ValueError:
        return False


def _to_python(val: str):
    """Convert TAC literal string to a Python value."""
    if val == "true":
        return True
    if val == "false":
        return False
    return int(val)


def _from_python(val) -> str:
    """Convert a Python value back to a TAC literal string."""
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


_OPS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<":  lambda a, b: a < b,
    ">":  lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
    "AND": lambda a, b: bool(a) and bool(b),
    "OR":  lambda a, b: bool(a) or  bool(b),
}


# ─────────────────────────────────────────────────────────────────────
# OPTIMIZER
# ─────────────────────────────────────────────────────────────────────

class Optimizer:
    """
    Runs a multi-pass optimization pipeline over a TAC instruction list.
    Each pass iterates until no more changes occur (fixed-point).
    """

    def __init__(self, instructions: List[TACInstruction]):
        self.original    = list(instructions)
        self.code        = list(instructions)
        self.fold_count  = 0
        self.dead_count  = 0

    # ── Public API ───────────────────────────────────────────────────

    def optimize(self) -> List[TACInstruction]:
        """Run all passes until stable."""
        changed = True
        while changed:
            before = len(self.code)
            self.code = self._constant_folding(self.code)
            self.code = self._dead_code_elimination(self.code)
            changed = len(self.code) != before
        return self.code

    # ── Pass 1: Constant Folding ─────────────────────────────────────

    def _constant_folding(self, code: List[TACInstruction]) -> List[TACInstruction]:
        """
        For every COMPARE instruction where BOTH operands are literals,
        compute the result at compile time and replace with an ASSIGN.

        Example:
          BEFORE:  t0 = player.light == false    (not foldable — player.light unknown)
          BEFORE:  t0 = 1 == 1                   (foldable!)
          AFTER:   t0 = true
        """
        result = []
        for instr in code:
            if instr.op == "COMPARE":
                if _is_literal(instr.arg1) and _is_literal(instr.arg2):
                    op_fn = _OPS.get(instr.label)
                    if op_fn:
                        try:
                            a   = _to_python(instr.arg1)
                            b   = _to_python(instr.arg2)
                            val = _from_python(op_fn(a, b))
                            result.append(TACInstruction(
                                op="ASSIGN", result=instr.result, arg1=val,
                                comment=f"[folded: {instr.arg1} {instr.label} {instr.arg2}]"
                            ))
                            self.fold_count += 1
                            continue
                        except Exception:
                            pass
            result.append(instr)
        return result

    # ── Pass 2: Dead Code Elimination ────────────────────────────────

    def _dead_code_elimination(self, code: List[TACInstruction]) -> List[TACInstruction]:
        """
        Remove instructions that can never execute:

        Case A — IF_FALSE with a constant condition:
          IF_FALSE true  GOTO L  →  remove (branch never taken)
          IF_FALSE false GOTO L  →  GOTO L  (branch always taken)

        Case B — Unreachable code after unconditional GOTO:
          GOTO L0
          PRINT "x"   ← unreachable — eliminated
          LOOK        ← unreachable — eliminated
        L0:
        """
        result = []
        i = 0
        while i < len(code):
            instr = code[i]

            # Case A: constant IF_FALSE
            if instr.op == "IF_FALSE" and _is_literal(instr.arg1):
                val = _to_python(instr.arg1)
                if val:
                    # condition is TRUE → branch NOT taken → remove IF_FALSE
                    self.dead_count += 1
                    i += 1
                    continue
                else:
                    # condition is FALSE → branch ALWAYS taken → replace with GOTO
                    result.append(TACInstruction(
                        op="GOTO", label=instr.label,
                        comment="[dce: IF_FALSE false → GOTO]"
                    ))
                    self.dead_count += 1
                    i += 1
                    continue

            result.append(instr)

            # Case B: skip unreachable code after GOTO
            if instr.op == "GOTO":
                i += 1
                while i < len(code) and code[i].op != "LABEL":
                    self.dead_count += 1
                    i += 1
                continue

            i += 1

        return result


# ─────────────────────────────────────────────────────────────────────
# PRETTY PRINTER  (shown with --debug)
# ─────────────────────────────────────────────────────────────────────

def print_optimized(original: List[TACInstruction],
                    optimized: List[TACInstruction],
                    fold_count: int,
                    dead_count: int) -> None:
    sep = "─" * 60
    print(f"\n{sep}")
    print(f"{'OPTIMIZER REPORT':^60}")
    print(sep)
    print(f"  Instructions before : {len(original)}")
    print(f"  Instructions after  : {len(optimized)}")
    print(f"  Constants folded    : {fold_count}")
    print(f"  Dead instructions   : {dead_count}")
    print(f"\n  --- Optimized TAC ---")
    for i, instr in enumerate(optimized):
        comment = f"   # {instr.comment}" if instr.comment else ""
        print(f"  {i:>3}  {instr}{comment}")
    print(f"{sep}\n")


# ─────────────────────────────────────────────────────────────────────
# QUICK SELF-TEST
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from src.lexer import Lexer
    from src.parser import Parser
    from src.ir_generator import TACGenerator, print_tac

    sample = """\
IF player.light == false THEN
  PRINT "Too dark."
ELSE
  PRINT "You can see."
END
"""
    tokens = Lexer(sample).tokenize()
    ast    = Parser(tokens).parse()
    gen    = TACGenerator()
    code   = gen.generate(ast)

    print("=== BEFORE OPTIMIZATION ===")
    print_tac(code)

    opt  = Optimizer(code)
    optimized = opt.optimize()

    print("=== AFTER OPTIMIZATION ===")
    print_optimized(code, optimized, opt.fold_count, opt.dead_count)