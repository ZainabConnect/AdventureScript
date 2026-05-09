"""
AdventureScript Compiler - Phase 4: Intermediate Representation (TAC)
======================================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Generates Three-Address Code (TAC) from the AST.

TAC is a simple, linear instruction format where each instruction has:
    result = operand1  op  operand2
or is a control-flow instruction (GOTO, IF_FALSE, LABEL).

This IR is:
  - Easy to analyze for optimization (Phase 5)
  - Easy to translate to bytecode (Phase 6)
  - Easy to print for the --debug flag

Compiler Phase : 4 of 6 — IR Generation
Input          : Program AST node
Output         : List[TACInstruction]
"""

from dataclasses import dataclass
from typing import Optional, List
from src.ast_nodes import (
    Program, RoomDecl, ExitDecl, ItemDecl,
    IfStmt, PrintStmt, AssignStmt,
    MoveStmt, TakeStmt, DropStmt, LookStmt, TalkStmt,
    BinaryExpr, UnaryExpr, MemberExpr, IdentExpr,
    NumberLiteral, StringLiteral, BoolLiteral,
    IdentExpr, ASTNode
)


# ─────────────────────────────────────────────────────────────────────
# TAC INSTRUCTION SET
# ─────────────────────────────────────────────────────────────────────

@dataclass
class TACInstruction:
    """
    One Three-Address Code instruction.

    op      : operation name (see opcodes below)
    arg1    : first operand  (str or None)
    arg2    : second operand (str or None)
    result  : destination    (str or None)
    label   : jump target    (str or None)
    comment : human-readable annotation
    """
    op:      str
    arg1:    Optional[str] = None
    arg2:    Optional[str] = None
    result:  Optional[str] = None
    label:   Optional[str] = None
    comment: Optional[str] = None

    def __str__(self):
        # Pretty-print format for --debug output
        if self.op == "LABEL":
            return f"{self.label}:"
        if self.op == "GOTO":
            return f"    GOTO {self.label}"
        if self.op == "IF_FALSE":
            return f"    IF_FALSE {self.arg1} GOTO {self.label}"
        if self.op == "ASSIGN":
            return f"    {self.result} = {self.arg1}"
        if self.op == "BINOP":
            return f"    {self.result} = {self.arg1} {self.arg2} {self.result}"
        if self.op == "PRINT":
            return f"    PRINT {self.arg1}"
        if self.op == "MOVE":
            return f"    MOVE {self.arg1}"
        if self.op == "TAKE":
            return f"    TAKE {self.arg1}"
        if self.op == "DROP":
            return f"    DROP {self.arg1}"
        if self.op == "LOOK":
            return f"    LOOK"
        if self.op == "TALK":
            return f"    TALK {self.arg1}"
        if self.op == "DEFINE_ROOM":
            return f"    DEFINE_ROOM {self.arg1}"
        if self.op == "SET_DESC":
            return f"    SET_DESC {self.arg1} {self.arg2}"
        if self.op == "ADD_EXIT":
            return f"    ADD_EXIT {self.arg1} => {self.arg2}"
        if self.op == "DEFINE_ITEM":
            return f"    DEFINE_ITEM {self.arg1}"
        if self.op == "END_ROOM":
            return f"    END_ROOM {self.arg1}"
        if self.op == "PLACE_ITEM":
            return f"    PLACE_ITEM {self.arg2} in {self.arg1}"
        if self.op == "END_ITEM":
            return f"    END_ITEM {self.arg1}"
        if self.op == "COMPARE":
            return f"    {self.result} = {self.arg1} {self.label} {self.arg2}"
        return f"    {self.op} {self.arg1 or ''} {self.arg2 or ''} {self.result or ''}"


# ─────────────────────────────────────────────────────────────────────
# TAC GENERATOR
# ─────────────────────────────────────────────────────────────────────

class TACGenerator:
    """
    Walks the AST and emits TAC instructions.

    Usage:
        gen  = TACGenerator()
        code = gen.generate(program_ast)
    """

    def __init__(self):
        self.instructions: List[TACInstruction] = []
        self._temp_count  = 0    # t0, t1, t2 ...
        self._label_count = 0    # L0, L1, L2 ...

    # ── Helpers ──────────────────────────────────────────────────────

    def _new_temp(self) -> str:
        name = f"t{self._temp_count}"
        self._temp_count += 1
        return name

    def _new_label(self) -> str:
        name = f"L{self._label_count}"
        self._label_count += 1
        return name

    def _emit(self, instr: TACInstruction):
        self.instructions.append(instr)

    # ── Public API ───────────────────────────────────────────────────

    def generate(self, program: Program) -> List[TACInstruction]:
        for node in program.declarations:
            self._gen_node(node)
        return self.instructions

    # ── Node dispatch ────────────────────────────────────────────────

    def _gen_node(self, node: ASTNode):
        if isinstance(node, RoomDecl):
            self._gen_room(node)
        elif isinstance(node, ItemDecl):
            self._gen_item(node)
        elif isinstance(node, IfStmt):
            self._gen_if(node)
        elif isinstance(node, PrintStmt):
            self._gen_print(node)
        elif isinstance(node, AssignStmt):
            self._gen_assign(node)
        elif isinstance(node, MoveStmt):
            self._emit(TACInstruction(op="MOVE", arg1=node.direction))
        elif isinstance(node, TakeStmt):
            self._emit(TACInstruction(op="TAKE", arg1=node.item))
        elif isinstance(node, DropStmt):
            self._emit(TACInstruction(op="DROP", arg1=node.item))
        elif isinstance(node, LookStmt):
            self._emit(TACInstruction(op="LOOK"))
        elif isinstance(node, TalkStmt):
            self._emit(TACInstruction(op="TALK", arg1=node.target))

    # ── Room ─────────────────────────────────────────────────────────

    def _gen_room(self, node: RoomDecl):
        self._emit(TACInstruction(op="DEFINE_ROOM", arg1=node.name))
        if node.description:
            self._emit(TACInstruction(op="SET_DESC",
                                      arg1=node.name, arg2=f'"{node.description}"'))
        for ex in node.exits:
            self._emit(TACInstruction(op="ADD_EXIT",
                                      arg1=f"{node.name}.{ex.direction}",
                                      arg2=ex.target))
        for stmt in node.body:
            if isinstance(stmt, IdentExpr) and stmt.name.startswith("__room_item__"):
                item_name = stmt.name.replace("__room_item__", "")
                self._emit(TACInstruction(op="PLACE_ITEM",
                                          arg1=node.name, arg2=item_name))
            else:
                self._gen_node(stmt)
        self._emit(TACInstruction(op="END_ROOM", arg1=node.name))

    # ── Item ─────────────────────────────────────────────────────────

    def _gen_item(self, node: ItemDecl):
        self._emit(TACInstruction(op="DEFINE_ITEM", arg1=node.name))
        if node.description:
            self._emit(TACInstruction(op="SET_DESC",
                                      arg1=node.name, arg2=f'"{node.description}"'))
        if node.on_use:
            self._emit(TACInstruction(op="LABEL", label=f"USE_{node.name}"))
            self._gen_node(node.on_use)
        self._emit(TACInstruction(op="END_ITEM", arg1=node.name))

    # ── IF / THEN / ELSE ─────────────────────────────────────────────

    def _gen_if(self, node: IfStmt):
        """
        TAC pattern for IF cond THEN ... ELSE ... END:

            <evaluate condition into t0>
            IF_FALSE t0 GOTO L_else
            <then body>
            GOTO L_end
        L_else:
            <else body>           (if any)
        L_end:
        """
        cond_temp = self._gen_expr(node.condition)

        label_else = self._new_label()
        label_end  = self._new_label()

        self._emit(TACInstruction(op="IF_FALSE", arg1=cond_temp, label=label_else))

        # Then body
        for stmt in node.then_body:
            self._gen_node(stmt)

        self._emit(TACInstruction(op="GOTO", label=label_end))
        self._emit(TACInstruction(op="LABEL", label=label_else))

        # Else body
        for stmt in node.else_body:
            self._gen_node(stmt)

        self._emit(TACInstruction(op="LABEL", label=label_end))

    # ── PRINT ────────────────────────────────────────────────────────

    def _gen_print(self, node: PrintStmt):
        val = self._gen_expr(node.value)
        self._emit(TACInstruction(op="PRINT", arg1=val))

    # ── ASSIGN ───────────────────────────────────────────────────────

    def _gen_assign(self, node: AssignStmt):
        val_temp = self._gen_expr(node.value)
        target   = self._expr_to_str(node.target)
        self._emit(TACInstruction(op="ASSIGN", result=target, arg1=val_temp))

    # ── Expression → temp variable ───────────────────────────────────

    def _gen_expr(self, node: ASTNode) -> str:
        """
        Recursively emit TAC for an expression.
        Returns the name of the temp/variable holding the result.
        """
        if isinstance(node, NumberLiteral):
            return str(node.value)

        if isinstance(node, StringLiteral):
            return f'"{node.value}"'

        if isinstance(node, BoolLiteral):
            return "true" if node.value else "false"

        if isinstance(node, IdentExpr):
            return node.name

        if isinstance(node, MemberExpr):
            return f"{node.obj}.{node.member}"

        if isinstance(node, BinaryExpr):
            left  = self._gen_expr(node.left)
            right = self._gen_expr(node.right)
            temp  = self._new_temp()
            self._emit(TACInstruction(
                op="COMPARE", result=temp,
                arg1=left, arg2=right, label=node.op
            ))
            return temp

        if isinstance(node, UnaryExpr):
            operand = self._gen_expr(node.operand)
            temp    = self._new_temp()
            self._emit(TACInstruction(op="ASSIGN", result=temp,
                                      arg1=f"NOT {operand}"))
            return temp

        return "unknown"

    def _expr_to_str(self, node: ASTNode) -> str:
        """Convert an expression node to a string name (no code emitted)."""
        if isinstance(node, MemberExpr):
            return f"{node.obj}.{node.member}"
        if isinstance(node, IdentExpr):
            return node.name
        return "_unknown"


# ─────────────────────────────────────────────────────────────────────
# PRETTY PRINTER  (shown with --debug)
# ─────────────────────────────────────────────────────────────────────

def print_tac(instructions: List[TACInstruction]) -> None:
    sep = "─" * 55
    print(f"\n{sep}")
    print(f"{'THREE-ADDRESS CODE (TAC)':^55}")
    print(sep)
    for i, instr in enumerate(instructions):
        print(f"  {i:>3}  {instr}")
    print(f"{sep}\n")


# ─────────────────────────────────────────────────────────────────────
# QUICK SELF-TEST
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from src.lexer import Lexer
    from src.parser import Parser

    sample = """\
ROOM dark_forest
  DESCRIPTION "You stand at the edge of a dark forest."
  EXIT north => castle_gate
END

IF player.light == false THEN
  PRINT "Too dark to proceed."
ELSE
  PRINT "You move forward."
END

ITEM lantern
  DESCRIPTION "An old brass lantern."
  ON USE: player.light = true
END
"""
    tokens = Lexer(sample).tokenize()
    ast    = Parser(tokens).parse()
    gen    = TACGenerator()
    code   = gen.generate(ast)
    print_tac(code)