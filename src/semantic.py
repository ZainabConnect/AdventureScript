"""
AdventureScript Compiler - Phase 3: Semantic Analysis
======================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Walks the AST produced by the Parser and performs:
  1. Symbol Table construction   — records every room, item, and variable
  2. Scope management            — global scope + per-room local scope
  3. Type checking               — validates assignments and comparisons
  4. Reference validation        — catches use of undeclared rooms/items
  5. Error collection            — gathers ALL semantic errors (not just first)

Compiler Phase : 3 of 6 — Semantic Analysis
Input          : Program AST node
Output         : SymbolTable  +  list of SemanticError
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict
from src.ast_nodes import (
    Program, RoomDecl, ExitDecl, ItemDecl,
    IfStmt, PrintStmt, AssignStmt,
    MoveStmt, TakeStmt, DropStmt, LookStmt, TalkStmt,
    BinaryExpr, UnaryExpr, MemberExpr, IdentExpr,
    NumberLiteral, StringLiteral, BoolLiteral,
    ASTNode
)


# ─────────────────────────────────────────────────────────────────────
# SYMBOL TABLE STRUCTURES
# ─────────────────────────────────────────────────────────────────────

@dataclass
class Symbol:
    """One entry in the symbol table."""
    name:      str
    kind:      str          # 'room' | 'item' | 'variable' | 'exit'
    type:      str          # 'string' | 'int' | 'bool' | 'room_ref' | 'unknown'
    scope:     str          # 'global' | room name
    line:      int  = 0
    col:       int  = 0
    defined:   bool = True  # False means referenced but never declared


class Scope:
    """
    A single lexical scope (global or room-local).
    Maps identifier names → Symbol objects.
    """
    def __init__(self, name: str, parent: Optional["Scope"] = None):
        self.name    = name
        self.parent  = parent
        self.symbols: Dict[str, Symbol] = {}

    def define(self, sym: Symbol):
        self.symbols[sym.name] = sym

    def lookup(self, name: str) -> Optional[Symbol]:
        """Search this scope, then parent scopes."""
        if name in self.symbols:
            return self.symbols[name]
        if self.parent:
            return self.parent.lookup(name)
        return None

    def lookup_local(self, name: str) -> Optional[Symbol]:
        return self.symbols.get(name)


class SymbolTable:
    """
    Two-level scope hierarchy:
      global_scope  — rooms, items, player variables
        └── room_scope  — per-room local variables and exits
    """
    def __init__(self):
        self.global_scope  = Scope("global")
        self.room_scopes:  Dict[str, Scope] = {}
        self.current_scope = self.global_scope

    def enter_room(self, name: str):
        scope = Scope(name, parent=self.global_scope)
        self.room_scopes[name] = scope
        self.current_scope = scope

    def exit_room(self):
        self.current_scope = self.global_scope

    def define(self, sym: Symbol):
        self.current_scope.define(sym)

    def lookup(self, name: str) -> Optional[Symbol]:
        return self.current_scope.lookup(name)

    def print_table(self):
        """Pretty-print the full symbol table (shown with --debug)."""
        sep = "─" * 70
        print(f"\n{sep}")
        print(f"{'SYMBOL TABLE':^70}")
        print(sep)

        # Global scope
        print(f"\n  SCOPE: global")
        print(f"  {'NAME':<20} {'KIND':<12} {'TYPE':<10} {'LINE'}")
        print(f"  {'─'*55}")
        for sym in self.global_scope.symbols.values():
            print(f"  {sym.name:<20} {sym.kind:<12} {sym.type:<10} {sym.line}")

        # Room-local scopes
        for rname, scope in self.room_scopes.items():
            if scope.symbols:
                print(f"\n  SCOPE: {rname}")
                print(f"  {'NAME':<20} {'KIND':<12} {'TYPE':<10} {'LINE'}")
                print(f"  {'─'*55}")
                for sym in scope.symbols.values():
                    print(f"  {sym.name:<20} {sym.kind:<12} {sym.type:<10} {sym.line}")

        print(f"\n{sep}\n")


# ─────────────────────────────────────────────────────────────────────
# SEMANTIC ERROR
# ─────────────────────────────────────────────────────────────────────

@dataclass
class SemanticError:
    message: str
    line:    int
    col:     int

    def __str__(self):
        return f"[Semantic Error] Line {self.line}, Col {self.col}: {self.message}"


# ─────────────────────────────────────────────────────────────────────
# SEMANTIC ANALYZER
# ─────────────────────────────────────────────────────────────────────

class SemanticAnalyzer:
    """
    Walks the AST in two passes:
      Pass 1 — collect all room and item names into global scope
               (so forward references work)
      Pass 2 — full type-checking and reference validation
    """

    def __init__(self):
        self.table  = SymbolTable()
        self.errors: List[SemanticError] = []

    # ── Public API ───────────────────────────────────────────────────

    def analyze(self, program: Program) -> SymbolTable:
        self._pass1_collect(program)
        self._pass2_check(program)
        return self.table

    # ── Pass 1: collect declarations ─────────────────────────────────

    def _pass1_collect(self, program: Program):
        """Register every ROOM and ITEM name into the global scope."""
        for node in program.declarations:
            if isinstance(node, RoomDecl):
                self.table.define(Symbol(
                    name=node.name, kind="room", type="room_ref",
                    scope="global", line=node.line, col=node.col
                ))
            elif isinstance(node, ItemDecl):
                self.table.define(Symbol(
                    name=node.name, kind="item", type="string",
                    scope="global", line=node.line, col=node.col
                ))

        # Built-in player variables
        for var, typ in [("light", "bool"), ("score", "int"), ("health", "int")]:
            self.table.global_scope.define(Symbol(
                name=f"player.{var}", kind="variable", type=typ,
                scope="global", line=0
            ))

    # ── Pass 2: type-check and validate references ───────────────────

    def _pass2_check(self, program: Program):
        for node in program.declarations:
            self._check_node(node)

    def _check_node(self, node: ASTNode):
        if isinstance(node, RoomDecl):
            self._check_room(node)
        elif isinstance(node, ItemDecl):
            self._check_item(node)
        elif isinstance(node, IfStmt):
            self._check_if(node)
        elif isinstance(node, PrintStmt):
            self._check_expr(node.value)
        elif isinstance(node, AssignStmt):
            self._check_assign(node)
        elif isinstance(node, MoveStmt):
            pass   # direction is runtime-checked
        elif isinstance(node, TakeStmt):
            self._check_ref(node.item, "item", node.line, node.col)
        elif isinstance(node, DropStmt):
            self._check_ref(node.item, "item", node.line, node.col)

    def _check_room(self, node: RoomDecl):
        self.table.enter_room(node.name)

        # Register exits as local symbols
        for ex in node.exits:
            # Validate that target room exists (warn if not found)
            if not self.table.global_scope.lookup(ex.target):
                self._warn(
                    f"Exit target '{ex.target}' is not declared as a ROOM "
                    f"(may be defined later or in another file)",
                    ex.line, ex.col
                )
            self.table.define(Symbol(
                name=ex.direction, kind="exit", type="room_ref",
                scope=node.name, line=ex.line, col=ex.col
            ))

        for stmt in node.body:
            self._check_node(stmt)

        self.table.exit_room()

    def _check_item(self, node: ItemDecl):
        if node.on_use:
            self._check_node(node.on_use)

    def _check_if(self, node: IfStmt):
        cond_type = self._check_expr(node.condition)
        if cond_type not in ("bool", "unknown"):
            self._error(
                f"IF condition must be boolean, got '{cond_type}'",
                node.line, node.col
            )
        for stmt in node.then_body:
            self._check_node(stmt)
        for stmt in node.else_body:
            self._check_node(stmt)

    def _check_assign(self, node: AssignStmt):
        target_type = self._check_expr(node.target)
        value_type  = self._check_expr(node.value)

        if target_type != "unknown" and value_type != "unknown":
            if target_type != value_type:
                self._error(
                    f"Type mismatch: cannot assign '{value_type}' to '{target_type}'",
                    node.line, node.col
                )

        # Register variable in symbol table if it's a member expression
        if isinstance(node.target, MemberExpr):
            key = f"{node.target.obj}.{node.target.member}"
            if not self.table.lookup(key):
                self.table.define(Symbol(
                    name=key, kind="variable", type=value_type,
                    scope=self.table.current_scope.name,
                    line=node.line, col=node.col
                ))

    def _check_ref(self, name: str, kind: str, line: int, col: int):
        sym = self.table.lookup(name)
        if sym is None:
            self._error(f"Undeclared {kind} '{name}'", line, col)
        elif sym.kind != kind:
            self._error(f"'{name}' is a {sym.kind}, expected a {kind}", line, col)

    # ── Expression type inference ─────────────────────────────────────

    def _check_expr(self, node: ASTNode) -> str:
        """Return the inferred type string of an expression node."""
        if node is None:
            return "unknown"

        if isinstance(node, NumberLiteral):
            return "int"
        if isinstance(node, StringLiteral):
            return "string"
        if isinstance(node, BoolLiteral):
            return "bool"

        if isinstance(node, MemberExpr):
            key = f"{node.obj}.{node.member}"
            sym = self.table.lookup(key)
            if sym:
                return sym.type
            # Auto-register unknown player vars as 'unknown'
            return "unknown"

        if isinstance(node, IdentExpr):
            sym = self.table.lookup(node.name)
            if sym:
                return sym.type
            return "unknown"

        if isinstance(node, BinaryExpr):
            left_t  = self._check_expr(node.left)
            right_t = self._check_expr(node.right)
            if node.op in ("==", "!=", "<", ">", "<=", ">="):
                return "bool"
            if node.op in ("AND", "OR"):
                return "bool"
            return "unknown"

        if isinstance(node, UnaryExpr):
            if node.op == "NOT":
                return "bool"
            return "unknown"

        return "unknown"

    # ── Error helpers ─────────────────────────────────────────────────

    def _error(self, msg: str, line: int, col: int):
        self.errors.append(SemanticError(msg, line, col))

    def _warn(self, msg: str, line: int, col: int):
        # Warnings printed but don't stop compilation
        print(f"[Warning] Line {line}: {msg}")

    def print_errors(self):
        for e in self.errors:
            print(e)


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
  EXIT south => village_square
END

IF player.light == false THEN
  PRINT "Too dark."
ELSE
  PRINT "You can see."
END

ITEM lantern
  DESCRIPTION "An old brass lantern."
  ON USE: player.light = true
END
"""
    tokens = Lexer(sample).tokenize()
    ast    = Parser(tokens).parse()
    sa     = SemanticAnalyzer()
    table  = sa.analyze(ast)
    table.print_table()
    if sa.errors:
        sa.print_errors()
    else:
        print("No semantic errors found.")