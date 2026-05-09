"""
AdventureScript Compiler - Phase 6: Code Generation
=====================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Translates optimized TAC into AdventureScript VM (AVM) bytecode.

The bytecode is a compact binary-like format stored as a list of
(opcode, *args) tuples, serialized to a .avm file using Python's
pickle module for simplicity and portability.

Bytecode opcodes mirror the TAC operations but are more concrete:
  DEFINE_ROOM name desc
  ADD_EXIT    room dir target
  DEFINE_ITEM name desc
  SET_USE     item body_start body_end
  LOAD        value        → push value onto stack
  STORE       varname      → pop stack → variable
  LOAD_VAR    varname      → push variable value onto stack
  COMPARE     op           → pop 2, push bool result
  IF_FALSE    label        → pop condition, jump if false
  GOTO        label        → unconditional jump
  LABEL       name         → jump target marker
  PRINT       (uses top of stack)
  MOVE        direction
  TAKE        item
  DROP        item
  LOOK
  TALK        target
  HALT                     → end of program

Compiler Phase : 6 of 6 — Code Generation
Input          : List[TACInstruction]  (optimized)
Output         : List[tuple]  (bytecode) + .avm file
"""

import pickle
from typing import List, Tuple, Any
from src.ir_generator import TACInstruction


# ─────────────────────────────────────────────────────────────────────
# BYTECODE INSTRUCTION
# ─────────────────────────────────────────────────────────────────────

# Each bytecode instruction is just a tuple: (opcode_string, *args)
Bytecode = List[Tuple]


# ─────────────────────────────────────────────────────────────────────
# CODE GENERATOR
# ─────────────────────────────────────────────────────────────────────

class CodeGenerator:
    """
    Translates optimized TAC → AVM bytecode.

    Usage:
        cg       = CodeGenerator()
        bytecode = cg.generate(tac_instructions)
        cg.write("output/game.avm")
    """

    def __init__(self):
        self.bytecode: Bytecode = []

    # ── Public API ───────────────────────────────────────────────────

    def generate(self, instructions: List[TACInstruction]) -> Bytecode:
        self.bytecode = []
        for instr in instructions:
            self._translate(instr)
        self.bytecode.append(("HALT",))
        return self.bytecode

    def write(self, path: str):
        """Serialize bytecode to a .avm file."""
        with open(path, "wb") as f:
            pickle.dump(self.bytecode, f)
        print(f"[✓] Bytecode written to {path}  ({len(self.bytecode)} instructions)")

    @staticmethod
    def load(path: str) -> Bytecode:
        """Load bytecode from a .avm file."""
        with open(path, "rb") as f:
            return pickle.load(f)

    # ── Translation ──────────────────────────────────────────────────

    def _translate(self, instr: TACInstruction):
        op = instr.op

        if op == "LABEL":
            self.bytecode.append(("LABEL", instr.label))

        elif op == "DEFINE_ROOM":
            self.bytecode.append(("DEFINE_ROOM", instr.arg1))

        elif op == "SET_DESC":
            self.bytecode.append(("SET_DESC", instr.arg1, instr.arg2.strip('"')))

        elif op == "ADD_EXIT":
            # arg1 = "room.direction",  arg2 = target
            parts = instr.arg1.split(".", 1)
            room  = parts[0]
            dire  = parts[1] if len(parts) > 1 else parts[0]
            self.bytecode.append(("ADD_EXIT", room, dire, instr.arg2))

        elif op == "PLACE_ITEM":
            self.bytecode.append(("PLACE_ITEM", instr.arg1, instr.arg2))

        elif op == "END_ROOM":
            self.bytecode.append(("END_ROOM", instr.arg1))

        elif op == "DEFINE_ITEM":
            self.bytecode.append(("DEFINE_ITEM", instr.arg1))

        elif op == "END_ITEM":
            self.bytecode.append(("END_ITEM", instr.arg1))

        elif op == "ASSIGN":
            # result = arg1
            val = instr.arg1
            # Push value onto stack, then store
            self.bytecode.append(("LOAD", self._parse_value(val)))
            self.bytecode.append(("STORE", instr.result))

        elif op == "COMPARE":
            # result = arg1 <op> arg2
            self.bytecode.append(("LOAD", self._parse_value(instr.arg1)))
            self.bytecode.append(("LOAD", self._parse_value(instr.arg2)))
            self.bytecode.append(("COMPARE", instr.label))
            self.bytecode.append(("STORE", instr.result))

        elif op == "IF_FALSE":
            self.bytecode.append(("LOAD_VAR", instr.arg1))
            self.bytecode.append(("IF_FALSE", instr.label))

        elif op == "GOTO":
            self.bytecode.append(("GOTO", instr.label))

        elif op == "PRINT":
            val = instr.arg1
            if val and val.startswith('"'):
                self.bytecode.append(("LOAD", val.strip('"')))
            else:
                self.bytecode.append(("LOAD_VAR", val))
            self.bytecode.append(("PRINT",))

        elif op == "MOVE":
            self.bytecode.append(("MOVE", instr.arg1))

        elif op == "TAKE":
            self.bytecode.append(("TAKE", instr.arg1))

        elif op == "DROP":
            self.bytecode.append(("DROP", instr.arg1))

        elif op == "LOOK":
            self.bytecode.append(("LOOK",))

        elif op == "TALK":
            self.bytecode.append(("TALK", instr.arg1))

    def _parse_value(self, val: str) -> Any:
        """Convert TAC literal string to a Python value for the bytecode."""
        if val is None:
            return None
        if val == "true":
            return True
        if val == "false":
            return False
        if val.startswith('"') and val.endswith('"'):
            return val[1:-1]
        try:
            return int(val)
        except ValueError:
            return val   # treat as variable name reference


# ─────────────────────────────────────────────────────────────────────
# PRETTY PRINTER  (shown with --debug)
# ─────────────────────────────────────────────────────────────────────

def print_bytecode(bytecode: Bytecode) -> None:
    sep = "─" * 55
    print(f"\n{sep}")
    print(f"{'AVM BYTECODE':^55}")
    print(sep)
    for i, instr in enumerate(bytecode):
        opcode = instr[0]
        args   = "  ".join(str(a) for a in instr[1:])
        if opcode == "LABEL":
            print(f"  {i:>3}  {instr[1]}:")
        else:
            print(f"  {i:>3}      {opcode:<14} {args}")
    print(f"{sep}\n")


# ─────────────────────────────────────────────────────────────────────
# QUICK SELF-TEST
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from src.lexer import Lexer
    from src.parser import Parser
    from src.ir_generator import TACGenerator
    from src.optimizer import Optimizer

    sample = """\
ROOM dark_forest
  DESCRIPTION "You stand at the edge of a dark forest."
  EXIT north => castle_gate
END

IF player.light == false THEN
  PRINT "Too dark."
ELSE
  PRINT "You move forward."
END

ITEM lantern
  DESCRIPTION "An old brass lantern."
  ON USE: player.light = true
END
"""
    tokens   = Lexer(sample).tokenize()
    ast      = Parser(tokens).parse()
    tac      = TACGenerator().generate(ast)
    opt      = Optimizer(tac)
    optimized = opt.optimize()

    cg = CodeGenerator()
    bc = cg.generate(optimized)
    print_bytecode(bc)
    cg.write("/tmp/test_game.avm")