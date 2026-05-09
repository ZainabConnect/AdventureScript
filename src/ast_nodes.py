"""
AdventureScript Compiler - AST Node Definitions
================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Every node in the Abstract Syntax Tree (AST) is defined here.
All fields have defaults so dataclass inheritance works cleanly.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Any


# ─────────────────────────────────────────────────────────────────────
# BASE
# ─────────────────────────────────────────────────────────────────────

@dataclass
class ASTNode:
    line: int = 0
    col:  int = 0


# ─────────────────────────────────────────────────────────────────────
# TOP-LEVEL
# ─────────────────────────────────────────────────────────────────────

@dataclass
class Program(ASTNode):
    declarations: List[Any] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────
# DECLARATIONS
# ─────────────────────────────────────────────────────────────────────

@dataclass
class ExitDecl(ASTNode):
    direction: str = ""
    target:    str = ""


@dataclass
class RoomDecl(ASTNode):
    name:        str       = ""
    description: str       = ""
    exits:       List[Any] = field(default_factory=list)
    body:        List[Any] = field(default_factory=list)


@dataclass
class ItemDecl(ASTNode):
    name:        str      = ""
    description: str      = ""
    on_use:      Any      = None


# ─────────────────────────────────────────────────────────────────────
# STATEMENTS
# ─────────────────────────────────────────────────────────────────────

@dataclass
class IfStmt(ASTNode):
    condition: Any      = None
    then_body: List[Any] = field(default_factory=list)
    else_body: List[Any] = field(default_factory=list)


@dataclass
class PrintStmt(ASTNode):
    value: Any = None


@dataclass
class AssignStmt(ASTNode):
    target: Any = None
    value:  Any = None


@dataclass
class MoveStmt(ASTNode):
    direction: str = ""


@dataclass
class TakeStmt(ASTNode):
    item: str = ""


@dataclass
class DropStmt(ASTNode):
    item: str = ""


@dataclass
class LookStmt(ASTNode):
    pass


@dataclass
class TalkStmt(ASTNode):
    target: str = ""


# ─────────────────────────────────────────────────────────────────────
# EXPRESSIONS
# ─────────────────────────────────────────────────────────────────────

@dataclass
class BinaryExpr(ASTNode):
    op:    str = ""
    left:  Any = None
    right: Any = None


@dataclass
class UnaryExpr(ASTNode):
    op:      str = ""
    operand: Any = None


@dataclass
class MemberExpr(ASTNode):
    obj:    str = ""
    member: str = ""


@dataclass
class IdentExpr(ASTNode):
    name: str = ""


@dataclass
class NumberLiteral(ASTNode):
    value: int = 0


@dataclass
class StringLiteral(ASTNode):
    value: str = ""


@dataclass
class BoolLiteral(ASTNode):
    value: bool = False


# ─────────────────────────────────────────────────────────────────────
# PRETTY PRINTER
# ─────────────────────────────────────────────────────────────────────

def print_ast(node: ASTNode, indent: int = 0) -> None:
    pad  = "  " * indent
    name = type(node).__name__

    if isinstance(node, Program):
        print(f"{pad}Program ({len(node.declarations)} declarations)")
        for d in node.declarations:
            print_ast(d, indent + 1)

    elif isinstance(node, RoomDecl):
        print(f"{pad}RoomDecl  name={node.name!r}")
        print(f"{pad}  desc={node.description!r}")
        for e in node.exits:
            print_ast(e, indent + 1)
        for s in node.body:
            print_ast(s, indent + 1)

    elif isinstance(node, ExitDecl):
        print(f"{pad}ExitDecl  {node.direction!r} => {node.target!r}")

    elif isinstance(node, ItemDecl):
        print(f"{pad}ItemDecl  name={node.name!r}")
        print(f"{pad}  desc={node.description!r}")
        if node.on_use:
            print(f"{pad}  on_use:")
            print_ast(node.on_use, indent + 2)

    elif isinstance(node, IfStmt):
        print(f"{pad}IfStmt")
        print(f"{pad}  condition:")
        print_ast(node.condition, indent + 2)
        print(f"{pad}  then:")
        for s in node.then_body:
            print_ast(s, indent + 2)
        if node.else_body:
            print(f"{pad}  else:")
            for s in node.else_body:
                print_ast(s, indent + 2)

    elif isinstance(node, PrintStmt):
        print(f"{pad}PrintStmt")
        if node.value:
            print_ast(node.value, indent + 1)

    elif isinstance(node, AssignStmt):
        print(f"{pad}AssignStmt")
        print(f"{pad}  target:"); print_ast(node.target, indent + 2)
        print(f"{pad}  value:");  print_ast(node.value,  indent + 2)

    elif isinstance(node, BinaryExpr):
        print(f"{pad}BinaryExpr  op={node.op!r}")
        print_ast(node.left,  indent + 1)
        print_ast(node.right, indent + 1)

    elif isinstance(node, MemberExpr):
        print(f"{pad}MemberExpr  {node.obj}.{node.member}")

    elif isinstance(node, IdentExpr):
        print(f"{pad}IdentExpr  {node.name!r}")

    elif isinstance(node, NumberLiteral):
        print(f"{pad}Number({node.value})")

    elif isinstance(node, StringLiteral):
        print(f"{pad}String({node.value!r})")

    elif isinstance(node, BoolLiteral):
        print(f"{pad}Bool({node.value})")

    elif isinstance(node, MoveStmt):
        print(f"{pad}MoveStmt  direction={node.direction!r}")

    elif isinstance(node, TakeStmt):
        print(f"{pad}TakeStmt  item={node.item!r}")

    elif isinstance(node, DropStmt):
        print(f"{pad}DropStmt  item={node.item!r}")

    elif isinstance(node, LookStmt):
        print(f"{pad}LookStmt")

    elif isinstance(node, TalkStmt):
        print(f"{pad}TalkStmt  target={node.target!r}")

    else:
        print(f"{pad}{name}")