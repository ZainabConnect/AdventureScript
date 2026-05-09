"""
AdventureScript Compiler - Phase 1: Lexical Analysis
=====================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

This module implements the Lexer (tokenizer) for the AdventureScript language.
It reads raw source code and produces a flat list of Token objects, one per
meaningful unit of the language. Whitespace and comments are discarded.

Compiler Phase: 1 of 6 — Lexical Analysis
Input:  Raw AdventureScript source code (string)
Output: List[Token]
"""

import re
from dataclasses import dataclass
from enum import Enum, auto


# ─────────────────────────────────────────────
# 1. TOKEN TYPES
# ─────────────────────────────────────────────

class TokenType(Enum):
    # ── Literals ──────────────────────────────
    NUMBER      = auto()   # e.g.  42
    STRING      = auto()   # e.g.  "hello world"
    BOOLEAN     = auto()   # true | false

    # ── Identifiers & Keywords ────────────────
    IDENTIFIER  = auto()   # e.g.  dark_forest, lantern
    KEYWORD     = auto()   # reserved words (see KEYWORDS set below)

    # ── Operators ─────────────────────────────
    ASSIGN      = auto()   # =
    ARROW       = auto()   # =>
    COMPARE     = auto()   # == != < > <= >=
    PLUS        = auto()   # +
    MINUS       = auto()   # -
    STAR        = auto()   # *
    SLASH       = auto()   # /

    # ── Punctuation ───────────────────────────
    COLON       = auto()   # :
    DOT         = auto()   # .
    LPAREN      = auto()   # (
    RPAREN      = auto()   # )
    COMMA       = auto()   # ,

    # ── Structure ─────────────────────────────
    NEWLINE     = auto()   # \n  (significant — marks end of statement)
    EOF         = auto()   # synthetic end-of-file token

    # ── Special ───────────────────────────────
    UNKNOWN     = auto()   # anything the lexer cannot classify → error


# All reserved words in AdventureScript.
# These are matched BEFORE identifiers so "END" is not mis-tokenized.
KEYWORDS = {
    # Block delimiters
    "ROOM", "END", "ITEM",
    # Descriptions / structure
    "DESCRIPTION", "EXIT", "ON",
    # Control flow
    "IF", "THEN", "ELSE",
    # Built-in actions
    "MOVE", "TAKE", "DROP", "LOOK", "TALK", "USE", "PRINT", "ITEMS",
    # Player namespace
    "PLAYER",
    # Logical operators
    "AND", "OR", "NOT",
}


# ─────────────────────────────────────────────
# 2. TOKEN DATACLASS
# ─────────────────────────────────────────────

@dataclass
class Token:
    """
    A single lexical unit produced by the Lexer.

    Attributes:
        type    : TokenType  — category of the token
        value   : str        — exact source text matched
        line    : int        — 1-based line number in source file
        column  : int        — 1-based column number of first character
    """
    type:   TokenType
    value:  str
    line:   int
    column: int

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.column})"


# ─────────────────────────────────────────────
# 3. LEXER ERROR
# ─────────────────────────────────────────────

class LexerError(Exception):
    """Raised when the lexer encounters a character it cannot tokenize."""
    def __init__(self, message: str, line: int, column: int):
        super().__init__(f"[Lexer Error] Line {line}, Col {column}: {message}")
        self.line   = line
        self.column = column


# ─────────────────────────────────────────────
# 4. TOKEN RULES  (order matters — longest match first)
# ─────────────────────────────────────────────
#
# Each entry is (regex_pattern, TokenType | None).
# None means "skip this match" (whitespace, comments).
#
# The master regex is built by joining all patterns with | so that
# re.match always picks the FIRST rule that matches at the current
# position — giving us implicit priority / longest-match semantics.

TOKEN_RULES = [
    # ── Skip ──────────────────────────────────────────────────────────
    (r'#[^\n]*',            None),           # single-line comment
    (r'[ \t\r]+',           None),           # horizontal whitespace

    # ── Multi-char operators (must come before single-char ones) ──────
    (r'=>',                 TokenType.ARROW),
    (r'==|!=|<=|>=|<|>',   TokenType.COMPARE),

    # ── Single-char operators ─────────────────────────────────────────
    (r'=',                  TokenType.ASSIGN),
    (r'\+',                 TokenType.PLUS),
    (r'-',                  TokenType.MINUS),
    (r'\*',                 TokenType.STAR),
    (r'/',                  TokenType.SLASH),

    # ── Punctuation ───────────────────────────────────────────────────
    (r':',                  TokenType.COLON),
    (r'\.',                 TokenType.DOT),
    (r'\(',                 TokenType.LPAREN),
    (r'\)',                 TokenType.RPAREN),
    (r',',                  TokenType.COMMA),

    # ── Literals ──────────────────────────────────────────────────────
    (r'"[^"\n]*"',          TokenType.STRING),   # double-quoted string
    (r'\d+',                TokenType.NUMBER),   # integer literal

    # ── Keywords & Identifiers ────────────────────────────────────────
    # Matched as IDENTIFIER first; then reclassified to KEYWORD below.
    (r'[A-Za-z_][A-Za-z0-9_]*', TokenType.IDENTIFIER),

    # ── Structure ─────────────────────────────────────────────────────
    (r'\n',                 TokenType.NEWLINE),
]

# Compile the master regex once at module load time for speed.
_MASTER_RE = re.compile(
    '|'.join(f'(?P<rule{i}>{pattern})' for i, (pattern, _) in enumerate(TOKEN_RULES))
)


# ─────────────────────────────────────────────
# 5. LEXER CLASS
# ─────────────────────────────────────────────

class Lexer:
    """
    Converts AdventureScript source text into a list of Token objects.

    Usage:
        lexer  = Lexer(source_code)
        tokens = lexer.tokenize()

    The tokenize() method returns every token EXCEPT:
      • whitespace / comments (silently dropped)
      • consecutive NEWLINEs are collapsed to one (cleaner parse input)

    A synthetic EOF token is always appended as the last element.
    """

    def __init__(self, source: str, filename: str = "<stdin>"):
        self.source   = source
        self.filename = filename

    # ── Public API ────────────────────────────────────────────────────

    def tokenize(self) -> list[Token]:
        tokens = []
        line   = 1
        line_start = 0   # char index where current line begins

        pos = 0
        source = self.source

        while pos < len(source):
            match = _MASTER_RE.match(source, pos)

            if not match:
                # Nothing matched → illegal character
                col = pos - line_start + 1
                bad_char = source[pos]
                raise LexerError(
                    f"Unexpected character {bad_char!r}",
                    line, col
                )

            # Which rule fired?
            rule_index = next(
                i for i, g in enumerate(match.groups()) if g is not None
            )
            pattern, tok_type = TOKEN_RULES[rule_index]
            text = match.group()
            col  = pos - line_start + 1

            if tok_type is None:
                # Skip token (whitespace / comment)
                pass
            elif tok_type == TokenType.NEWLINE:
                # Track line numbers; emit NEWLINE only if useful
                tokens.append(Token(TokenType.NEWLINE, text, line, col))
                line      += 1
                line_start = pos + 1
            elif tok_type == TokenType.IDENTIFIER:
                # Reclassify reserved words as KEYWORD
                upper = text.upper()
                if upper in KEYWORDS:
                    tokens.append(Token(TokenType.KEYWORD, upper, line, col))
                elif text in ('true', 'false'):
                    tokens.append(Token(TokenType.BOOLEAN, text, line, col))
                else:
                    tokens.append(Token(TokenType.IDENTIFIER, text, line, col))
            else:
                tokens.append(Token(tok_type, text, line, col))

            pos = match.end()

        # Collapse runs of NEWLINEs → single NEWLINE (cosmetic cleanup)
        tokens = self._collapse_newlines(tokens)

        # Always end with EOF
        tokens.append(Token(TokenType.EOF, '', line, 0))
        return tokens

    # ── Private helpers ───────────────────────────────────────────────

    @staticmethod
    def _collapse_newlines(tokens: list[Token]) -> list[Token]:
        """Remove duplicate consecutive NEWLINE tokens."""
        result = []
        prev_nl = False
        for tok in tokens:
            if tok.type == TokenType.NEWLINE:
                if not prev_nl:
                    result.append(tok)
                prev_nl = True
            else:
                prev_nl = False
                result.append(tok)
        return result


# ─────────────────────────────────────────────
# 6. PRETTY PRINTER  (used by --debug flag)
# ─────────────────────────────────────────────

def print_tokens(tokens: list[Token]) -> None:
    """Print a formatted token table — shown with --debug flag."""
    print(f"\n{'─'*55}")
    print(f"{'LEXER OUTPUT':^55}")
    print(f"{'─'*55}")
    print(f"{'LINE':>5}  {'COL':>4}  {'TYPE':<18}  {'VALUE'}")
    print(f"{'─'*55}")
    for tok in tokens:
        val = repr(tok.value) if tok.type == TokenType.STRING else tok.value
        print(f"{tok.line:>5}  {tok.column:>4}  {tok.type.name:<18}  {val}")
    print(f"{'─'*55}\n")


# ─────────────────────────────────────────────
# 7. QUICK SELF-TEST
# ─────────────────────────────────────────────

if __name__ == "__main__":
    sample = """\
ROOM dark_forest
  DESCRIPTION "You stand at the edge of a dark forest."
  EXIT north => castle_gate
  EXIT south => village_square
END

IF player.light == false THEN
  PRINT "It is too dark to proceed."
END

ITEM lantern
  DESCRIPTION "An old brass lantern."
  ON USE: player.light = true
END
"""
    lexer  = Lexer(sample, "sample.adv")
    tokens = lexer.tokenize()
    print_tokens(tokens)