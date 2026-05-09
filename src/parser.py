"""
AdventureScript Compiler - Phase 2: Syntax Analysis (Parser)
=============================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

Implements a hand-written Recursive Descent Parser for AdventureScript.

Compiler Phase : 2 of 6 — Syntax Analysis
Input          : List[Token]  (from Phase 1 Lexer)
Output         : Program AST node (root of the Abstract Syntax Tree)

Grammar (EBNF):
---------------
<program>     ::= <declaration>* EOF
<declaration> ::= <room_decl> | <item_decl> | <if_stmt> | <stmt>

<room_decl>   ::= ROOM IDENT NEWLINE
                    (DESCRIPTION STRING NEWLINE)?
                    (EXIT IDENT ARROW IDENT NEWLINE)*
                    <stmt>*
                  END NEWLINE?

<item_decl>   ::= ITEM IDENT NEWLINE
                    (DESCRIPTION STRING NEWLINE)?
                    (ON USE COLON <stmt> NEWLINE)?
                  END NEWLINE?

<if_stmt>     ::= IF <expr> THEN NEWLINE
                    <stmt>*
                  (ELSE NEWLINE <stmt>*)?
                  END NEWLINE?

<stmt>        ::= <print_stmt>
                | <assign_stmt>
                | <move_stmt>
                | <take_stmt>
                | <drop_stmt>
                | <look_stmt>
                | <talk_stmt>
                | <if_stmt>

<print_stmt>  ::= PRINT (STRING | <expr>) NEWLINE
<assign_stmt> ::= <member_expr> ASSIGN <expr> NEWLINE
<move_stmt>   ::= MOVE IDENT NEWLINE
<take_stmt>   ::= TAKE IDENT NEWLINE
<drop_stmt>   ::= DROP IDENT NEWLINE
<look_stmt>   ::= LOOK NEWLINE
<talk_stmt>   ::= TALK IDENT NEWLINE

<expr>        ::= <or_expr>
<or_expr>     ::= <and_expr> (OR <and_expr>)*
<and_expr>    ::= <not_expr> (AND <not_expr>)*
<not_expr>    ::= NOT <not_expr> | <cmp_expr>
<cmp_expr>    ::= <primary> (COMPARE <primary>)?
<primary>     ::= NUMBER | STRING | BOOLEAN | <member_expr> | IDENT

<member_expr> ::= IDENT DOT IDENT
"""

from src.lexer import Token, TokenType
from src.ast_nodes import (
    Program, RoomDecl, ExitDecl, ItemDecl,
    IfStmt, PrintStmt, AssignStmt,
    MoveStmt, TakeStmt, DropStmt, LookStmt, TalkStmt,
    BinaryExpr, UnaryExpr, MemberExpr, IdentExpr,
    NumberLiteral, StringLiteral, BoolLiteral,
    ASTNode
)


# ─────────────────────────────────────────────────────────────────────
# PARSER ERROR
# ─────────────────────────────────────────────────────────────────────

class ParseError(Exception):
    """Raised when the parser encounters unexpected tokens."""
    def __init__(self, message: str, token: Token):
        super().__init__(
            f"[Parse Error] Line {token.line}, Col {token.col if hasattr(token,'col') else token.column}: {message}"
        )
        self.token = token


# ─────────────────────────────────────────────────────────────────────
# PARSER CLASS
# ─────────────────────────────────────────────────────────────────────

class Parser:
    """
    Recursive Descent Parser for AdventureScript.

    Usage:
        parser = Parser(tokens)
        ast    = parser.parse()
    """

    def __init__(self, tokens: list[Token]):
        # Strip leading/trailing newlines for cleanliness
        self.tokens  = [t for t in tokens if t.type != TokenType.EOF or True]
        self.pos     = 0

    # ── Token navigation ─────────────────────────────────────────────

    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]   # return EOF

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _skip_newlines(self):
        """Consume any number of NEWLINE tokens silently."""
        while self._current().type == TokenType.NEWLINE:
            self._advance()

    def _expect(self, ttype: TokenType, value: str = None) -> Token:
        """
        Consume the current token and return it.
        Raise ParseError if type or value doesn't match.
        """
        tok = self._current()
        if tok.type != ttype:
            expected = f"{ttype.name}" + (f" '{value}'" if value else "")
            raise ParseError(
                f"Expected {expected}, got {tok.type.name} '{tok.value}'", tok
            )
        if value is not None and tok.value != value:
            raise ParseError(
                f"Expected '{value}', got '{tok.value}'", tok
            )
        return self._advance()

    def _match_keyword(self, *words: str) -> bool:
        """True if current token is a KEYWORD matching one of words."""
        tok = self._current()
        return tok.type == TokenType.KEYWORD and tok.value in words

    def _col(self, tok: Token) -> int:
        """Safe column accessor (handles both 'col' and 'column')."""
        return getattr(tok, 'col', getattr(tok, 'column', 0))

    # ── Public API ───────────────────────────────────────────────────

    def parse(self) -> Program:
        """Entry point — parse the full token stream into a Program node."""
        line = self._current().line
        declarations = []
        self._skip_newlines()

        while self._current().type != TokenType.EOF:
            decl = self._parse_declaration()
            if decl is not None:
                declarations.append(decl)
            self._skip_newlines()

        return Program(declarations=declarations, line=line, col=0)

    # ── Declaration dispatch ─────────────────────────────────────────

    def _parse_declaration(self) -> ASTNode:
        tok = self._current()

        if self._match_keyword("ROOM"):
            return self._parse_room()
        elif self._match_keyword("ITEM"):
            return self._parse_item()
        elif self._match_keyword("IF"):
            return self._parse_if()
        else:
            return self._parse_stmt()

    # ── ROOM declaration ─────────────────────────────────────────────

    def _parse_room(self) -> RoomDecl:
        """
        ROOM <name> NEWLINE
          DESCRIPTION <string> NEWLINE
          EXIT <dir> => <target> NEWLINE
          ...statements...
        END
        """
        tok  = self._expect(TokenType.KEYWORD, "ROOM")
        name_tok = self._expect(TokenType.IDENTIFIER)
        name = name_tok.value
        node = RoomDecl(name=name, line=tok.line, col=self._col(tok))
        self._skip_newlines()

        # DESCRIPTION clause
        if self._match_keyword("DESCRIPTION"):
            self._advance()
            desc_tok = self._expect(TokenType.STRING)
            node.description = desc_tok.value.strip('"')
            self._skip_newlines()

        # EXIT clauses
        while self._match_keyword("EXIT"):
            self._advance()
            dir_tok = self._expect(TokenType.IDENTIFIER)
            self._expect(TokenType.ARROW)
            tgt_tok = self._expect(TokenType.IDENTIFIER)
            node.exits.append(
                ExitDecl(direction=dir_tok.value, target=tgt_tok.value,
                         line=dir_tok.line, col=self._col(dir_tok))
            )
            self._skip_newlines()

        # ITEMS clause — items that start in this room
        if self._match_keyword("ITEMS"):
            self._advance()
            while (self._current().type == TokenType.IDENTIFIER
                   and self._current().type != TokenType.NEWLINE):
                item_tok = self._advance()
                node.body.append(
                    IdentExpr(name=f"__room_item__{item_tok.value}",
                               line=item_tok.line, col=self._col(item_tok))
                )
                if self._current().type == TokenType.NEWLINE:
                    break
            self._skip_newlines()

        # Body statements until END
        while not self._match_keyword("END") and self._current().type != TokenType.EOF:
            stmt = self._parse_stmt()
            if stmt:
                node.body.append(stmt)
            self._skip_newlines()

        self._expect(TokenType.KEYWORD, "END")
        self._skip_newlines()
        return node

    # ── ITEM declaration ─────────────────────────────────────────────

    def _parse_item(self) -> ItemDecl:
        """
        ITEM <name> NEWLINE
          DESCRIPTION <string> NEWLINE
          ON USE: <stmt>
        END
        """
        tok  = self._expect(TokenType.KEYWORD, "ITEM")
        name_tok = self._expect(TokenType.IDENTIFIER)
        node = ItemDecl(name=name_tok.value, line=tok.line, col=self._col(tok))
        self._skip_newlines()

        # DESCRIPTION
        if self._match_keyword("DESCRIPTION"):
            self._advance()
            desc_tok = self._expect(TokenType.STRING)
            node.description = desc_tok.value.strip('"')
            self._skip_newlines()

        # ON USE: <stmt>
        if self._match_keyword("ON"):
            self._advance()
            self._expect(TokenType.KEYWORD, "USE")
            self._expect(TokenType.COLON)
            node.on_use = self._parse_stmt()
            self._skip_newlines()

        self._expect(TokenType.KEYWORD, "END")
        self._skip_newlines()
        return node

    # ── IF statement ─────────────────────────────────────────────────

    def _parse_if(self) -> IfStmt:
        """
        IF <expr> THEN NEWLINE
          <stmts>
        [ELSE NEWLINE <stmts>]
        END
        """
        tok = self._expect(TokenType.KEYWORD, "IF")
        condition = self._parse_expr()
        self._expect(TokenType.KEYWORD, "THEN")
        self._skip_newlines()

        node = IfStmt(condition=condition, line=tok.line, col=self._col(tok))

        # then-body
        while (not self._match_keyword("ELSE") and
               not self._match_keyword("END") and
               self._current().type != TokenType.EOF):
            stmt = self._parse_stmt()
            if stmt:
                node.then_body.append(stmt)
            self._skip_newlines()

        # optional else-body
        if self._match_keyword("ELSE"):
            self._advance()
            self._skip_newlines()
            while (not self._match_keyword("END") and
                   self._current().type != TokenType.EOF):
                stmt = self._parse_stmt()
                if stmt:
                    node.else_body.append(stmt)
                self._skip_newlines()

        self._expect(TokenType.KEYWORD, "END")
        self._skip_newlines()
        return node

    # ── Statement dispatch ───────────────────────────────────────────

    def _parse_stmt(self) -> ASTNode:
        """Route to the correct statement parser based on current token."""
        tok = self._current()
        self._skip_newlines()
        tok = self._current()

        if self._match_keyword("PRINT"):
            return self._parse_print()
        elif self._match_keyword("MOVE"):
            return self._parse_move()
        elif self._match_keyword("TAKE"):
            return self._parse_take()
        elif self._match_keyword("DROP"):
            return self._parse_drop()
        elif self._match_keyword("LOOK"):
            return self._parse_look()
        elif self._match_keyword("TALK"):
            return self._parse_talk()
        elif self._match_keyword("IF"):
            return self._parse_if()
        elif (tok.type in (TokenType.IDENTIFIER, TokenType.KEYWORD) and self._peek().type == TokenType.DOT):
            # member assignment:  player.light = true
            return self._parse_assign()
        else:
            # Unknown token in statement position — skip with error recovery
            if tok.type not in (TokenType.EOF, TokenType.NEWLINE):
                self._advance()   # consume the bad token and keep going
            return None

    # ── Individual statements ────────────────────────────────────────

    def _parse_print(self) -> PrintStmt:
        tok = self._expect(TokenType.KEYWORD, "PRINT")
        val = self._parse_expr()
        self._skip_newlines()
        return PrintStmt(value=val, line=tok.line, col=self._col(tok))

    def _parse_assign(self) -> AssignStmt:
        tok    = self._current()
        target = self._parse_member_expr()
        self._expect(TokenType.ASSIGN)
        value  = self._parse_expr()
        self._skip_newlines()
        return AssignStmt(target=target, value=value, line=tok.line, col=self._col(tok))

    def _parse_move(self) -> MoveStmt:
        tok = self._expect(TokenType.KEYWORD, "MOVE")
        dir_tok = self._expect(TokenType.IDENTIFIER)
        self._skip_newlines()
        return MoveStmt(direction=dir_tok.value, line=tok.line, col=self._col(tok))

    def _parse_take(self) -> TakeStmt:
        tok     = self._expect(TokenType.KEYWORD, "TAKE")
        itm_tok = self._expect(TokenType.IDENTIFIER)
        self._skip_newlines()
        return TakeStmt(item=itm_tok.value, line=tok.line, col=self._col(tok))

    def _parse_drop(self) -> DropStmt:
        tok     = self._expect(TokenType.KEYWORD, "DROP")
        itm_tok = self._expect(TokenType.IDENTIFIER)
        self._skip_newlines()
        return DropStmt(item=itm_tok.value, line=tok.line, col=self._col(tok))

    def _parse_look(self) -> LookStmt:
        tok = self._expect(TokenType.KEYWORD, "LOOK")
        self._skip_newlines()
        return LookStmt(line=tok.line, col=self._col(tok))

    def _parse_talk(self) -> TalkStmt:
        tok     = self._expect(TokenType.KEYWORD, "TALK")
        tgt_tok = self._expect(TokenType.IDENTIFIER)
        self._skip_newlines()
        return TalkStmt(target=tgt_tok.value, line=tok.line, col=self._col(tok))

    # ── Expressions (recursive descent, lowest → highest precedence) ─

    def _parse_expr(self) -> ASTNode:
        return self._parse_or()

    def _parse_or(self) -> ASTNode:
        left = self._parse_and()
        while self._match_keyword("OR"):
            op_tok = self._advance()
            right  = self._parse_and()
            left   = BinaryExpr(op="OR", left=left, right=right,
                                line=op_tok.line, col=self._col(op_tok))
        return left

    def _parse_and(self) -> ASTNode:
        left = self._parse_not()
        while self._match_keyword("AND"):
            op_tok = self._advance()
            right  = self._parse_not()
            left   = BinaryExpr(op="AND", left=left, right=right,
                                line=op_tok.line, col=self._col(op_tok))
        return left

    def _parse_not(self) -> ASTNode:
        if self._match_keyword("NOT"):
            op_tok  = self._advance()
            operand = self._parse_not()
            return UnaryExpr(op="NOT", operand=operand,
                             line=op_tok.line, col=self._col(op_tok))
        return self._parse_comparison()

    def _parse_comparison(self) -> ASTNode:
        left = self._parse_primary()
        if self._current().type == TokenType.COMPARE:
            op_tok = self._advance()
            right  = self._parse_primary()
            return BinaryExpr(op=op_tok.value, left=left, right=right,
                              line=op_tok.line, col=self._col(op_tok))
        return left

    def _parse_primary(self) -> ASTNode:
        tok = self._current()

        if tok.type == TokenType.NUMBER:
            self._advance()
            return NumberLiteral(value=int(tok.value), line=tok.line, col=self._col(tok))

        if tok.type == TokenType.STRING:
            self._advance()
            return StringLiteral(value=tok.value.strip('"'), line=tok.line, col=self._col(tok))

        if tok.type == TokenType.BOOLEAN:
            self._advance()
            return BoolLiteral(value=(tok.value == "true"), line=tok.line, col=self._col(tok))

        if tok.type in (TokenType.IDENTIFIER, TokenType.KEYWORD):
            # Check for member access:  ident.member  OR  player.light
            if self._peek().type == TokenType.DOT:
                return self._parse_member_expr()
            if tok.type == TokenType.IDENTIFIER:
                self._advance()
                return IdentExpr(name=tok.value, line=tok.line, col=self._col(tok))

        # Fallback — return a dummy node so we don't crash on bad input
        self._advance()
        return IdentExpr(name=tok.value, line=tok.line, col=self._col(tok))

    def _parse_member_expr(self) -> MemberExpr:
        """Parse  object.member  (e.g. player.light)
        Accepts both IDENTIFIER and KEYWORD as the object name
        because 'player' is lexed as a KEYWORD.
        """
        tok = self._current()
        if tok.type not in (TokenType.IDENTIFIER, TokenType.KEYWORD):
            raise ParseError(f"Expected identifier, got {tok.type.name}", tok)
        obj_tok = self._advance()
        self._expect(TokenType.DOT)
        mem_tok = self._expect(TokenType.IDENTIFIER)
        return MemberExpr(obj=obj_tok.value.lower(), member=mem_tok.value,
                          line=obj_tok.line, col=self._col(obj_tok))


# ─────────────────────────────────────────────────────────────────────
# QUICK SELF-TEST
# ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from src.lexer import Lexer
    from src.ast_nodes import print_ast

    sample = """\
ROOM dark_forest
  DESCRIPTION "You stand at the edge of a dark forest."
  EXIT north => castle_gate
  EXIT south => village_square
END

IF player.light == false THEN
  PRINT "It is too dark to proceed."
ELSE
  PRINT "You move forward."
END

ITEM lantern
  DESCRIPTION "An old brass lantern."
  ON USE: player.light = true
END
"""
    tokens = Lexer(sample, "sample.adv").tokenize()
    ast    = Parser(tokens).parse()
    print_ast(ast)