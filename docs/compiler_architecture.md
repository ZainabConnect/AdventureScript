# AdventureScript Compiler Architecture

**Version:** 1.0  
**Team:** Zainab (23K0796) · Usman Siddiqui (23K0922) · Muhammad Zubair Sheikh (23K0759)  
**Course:** Compiler Construction · Semester Project

---

## 1. High-Level Architecture

```
  Source File (.adv)
        │
        ▼
  ┌─────────────┐
  │   Phase 1   │  src/lexer.py
  │    LEXER    │  Token categories + DFA
  └─────────────┘
        │ List[Token]
        ▼
  ┌─────────────┐
  │   Phase 2   │  src/parser.py + src/ast_nodes.py
  │   PARSER    │  Recursive Descent → AST
  └─────────────┘
        │ Program (AST root)
        ▼
  ┌─────────────┐
  │   Phase 3   │  src/semantic.py
  │  SEMANTIC   │  Symbol Table + Type Checking
  └─────────────┘
        │ SymbolTable + validated AST
        ▼
  ┌─────────────┐
  │   Phase 4   │  src/ir_generator.py
  │     IR      │  Three-Address Code (TAC)
  └─────────────┘
        │ List[TACInstruction]
        ▼
  ┌─────────────┐
  │   Phase 5   │  src/optimizer.py
  │  OPTIMIZER  │  Constant Folding + Dead Code Elim.
  └─────────────┘
        │ List[TACInstruction] (optimized)
        ▼
  ┌─────────────┐
  │   Phase 6   │  src/codegen.py
  │  CODE GEN   │  AVM Bytecode (.avm)
  └─────────────┘
        │ List[Tuple] (bytecode)
        ▼
  ┌─────────────┐
  │     AVM     │  src/avm.py
  │  RUNTIME    │  Executes bytecode, runs game
  └─────────────┘
        │
        ▼
  Terminal Game Output
```

---

## 2. Phase-by-Phase Breakdown

---

### Phase 1 — Lexical Analysis (`src/lexer.py`)

**Input:** Raw source text (string)  
**Output:** `List[Token]`

#### Design
The lexer uses a single compiled master regex built by joining all token rules with `|`. Python's regex engine applies **first-match priority**, which gives us implicit longest-match semantics without backtracking.

```python
TOKEN_RULES = [
    (r'#[^\n]*',            None),           # comment  → skip
    (r'[ \t\r]+',           None),           # spaces   → skip
    (r'=>',                 TokenType.ARROW),
    (r'==|!=|<=|>=|<|>',   TokenType.COMPARE),
    (r'=',                  TokenType.ASSIGN),
    (r'"[^"\n]*"',          TokenType.STRING),
    (r'\d+',                TokenType.NUMBER),
    (r'[A-Za-z_][A-Za-z0-9_]*', TokenType.IDENTIFIER),
    (r'\n',                 TokenType.NEWLINE),
]
```

**Keyword reclassification:** Identifiers matching any word in the `KEYWORDS` set are re-tagged as `KEYWORD` tokens after matching. This avoids 20+ separate regex rules.

**Error handling:** Any unmatched character raises `LexerError` with exact line and column.

**Token categories:**

| Category | Examples |
|----------|---------|
| KEYWORD | `ROOM`, `IF`, `PLAYER`, `END` |
| IDENTIFIER | `dark_forest`, `lantern` |
| STRING | `"A dark dungeon."` |
| NUMBER | `42`, `100` |
| BOOLEAN | `true`, `false` |
| ARROW | `=>` |
| ASSIGN | `=` |
| COMPARE | `==`, `!=`, `<`, `>` |
| COLON | `:` |
| DOT | `.` |
| NEWLINE | `\n` |
| EOF | end marker |

---

### Phase 2 — Syntax Analysis (`src/parser.py`, `src/ast_nodes.py`)

**Input:** `List[Token]`  
**Output:** `Program` (AST root node)

#### Design
A hand-written **Recursive Descent Parser** with one function per grammar rule. The parser follows the EBNF grammar defined in the Language Reference Manual.

**Key methods:**

| Method | Grammar Rule |
|--------|-------------|
| `parse()` | `<program>` |
| `_parse_room()` | `<room_decl>` |
| `_parse_item()` | `<item_decl>` |
| `_parse_if()` | `<if_stmt>` |
| `_parse_stmt()` | `<stmt>` dispatcher |
| `_parse_expr()` | `<expr>` → `<or_expr>` |
| `_parse_or()` | `<or_expr>` |
| `_parse_and()` | `<and_expr>` |
| `_parse_not()` | `<not_expr>` |
| `_parse_comparison()` | `<cmp_expr>` |
| `_parse_primary()` | `<primary>` |
| `_parse_member_expr()` | `<member_expr>` |

**AST Node types:**

```
Program
├── RoomDecl (name, description, exits[], body[])
│   └── ExitDecl (direction, target)
├── ItemDecl (name, description, on_use)
├── IfStmt (condition, then_body[], else_body[])
├── PrintStmt (value)
├── AssignStmt (target, value)
├── MoveStmt / TakeStmt / DropStmt / LookStmt / TalkStmt
├── BinaryExpr (op, left, right)
├── UnaryExpr (op, operand)
├── MemberExpr (obj, member)
├── IdentExpr (name)
├── NumberLiteral / StringLiteral / BoolLiteral
```

**Error recovery:** Unknown tokens in statement position are consumed and skipped rather than crashing, allowing the parser to report multiple errors.

---

### Phase 3 — Semantic Analysis (`src/semantic.py`)

**Input:** `Program` AST  
**Output:** `SymbolTable` + `List[SemanticError]`

#### Design
Two-pass analysis:

**Pass 1 — Collection:** All `ROOM` and `ITEM` names are registered in the global scope before any type-checking. This allows forward references (a room can exit to a room defined later in the file).

**Pass 2 — Validation:** The AST is walked recursively. Each node is checked for:
- Undeclared item/room references
- Type mismatches in assignments and conditions
- Invalid member access

#### Symbol Table Structure

```
SymbolTable
├── global_scope  (Scope)
│   ├── "dark_forest"     → Symbol(kind=room, type=room_ref)
│   ├── "lantern"         → Symbol(kind=item, type=string)
│   ├── "player.light"    → Symbol(kind=variable, type=bool)
│   ├── "player.health"   → Symbol(kind=variable, type=int)
│   └── "player.score"    → Symbol(kind=variable, type=int)
│
└── room_scopes  (Dict[str, Scope])
    └── "dark_forest"
        └── "north"       → Symbol(kind=exit, type=room_ref)
```

**Built-in player variables** (`player.light`, `player.health`, `player.score`) are pre-registered in the global scope before analysis begins.

---

### Phase 4 — IR Generation (`src/ir_generator.py`)

**Input:** `Program` AST  
**Output:** `List[TACInstruction]`

#### Design
Three-Address Code (TAC) is a linearized IR where each instruction has at most one operator and three operands:

```
result = arg1  op  arg2
```

**Instruction types:**

| Opcode | Format | Meaning |
|--------|--------|---------|
| `DEFINE_ROOM` | `DEFINE_ROOM name` | Declare a room |
| `SET_DESC` | `SET_DESC name "text"` | Set description |
| `ADD_EXIT` | `ADD_EXIT room.dir => target` | Add exit |
| `END_ROOM` | `END_ROOM name` | Close room |
| `DEFINE_ITEM` | `DEFINE_ITEM name` | Declare item |
| `END_ITEM` | `END_ITEM name` | Close item |
| `LABEL` | `L0:` | Jump target |
| `ASSIGN` | `result = arg1` | Variable store |
| `COMPARE` | `result = arg1 op arg2` | Comparison |
| `IF_FALSE` | `IF_FALSE t0 GOTO L1` | Conditional jump |
| `GOTO` | `GOTO L0` | Unconditional jump |
| `PRINT` | `PRINT arg1` | Output |
| `MOVE` | `MOVE direction` | Move player |
| `TAKE` / `DROP` | `TAKE item` | Inventory ops |
| `LOOK` / `TALK` | — | Game actions |

**IF/THEN/ELSE TAC pattern:**
```
  <evaluate condition → t0>
  IF_FALSE t0 GOTO L_else
  <then statements>
  GOTO L_end
L_else:
  <else statements>
L_end:
```

---

### Phase 5 — Optimization (`src/optimizer.py`)

**Input:** `List[TACInstruction]`  
**Output:** `List[TACInstruction]` (optimized)

#### Optimization 1: Constant Folding

Evaluates expressions with known constant operands at compile time.

```
BEFORE:  t0 = 1 == 1        (both operands are literals)
AFTER:   t0 = true          (computed at compile time)
```

Supported operators: `==`, `!=`, `<`, `>`, `<=`, `>=`, `AND`, `OR`

#### Optimization 2: Dead Code Elimination

Removes instructions that can never execute:

```
BEFORE:                      AFTER:
  IF_FALSE true GOTO L1  →   (removed — branch never taken)
  GOTO L0                →   GOTO L0
  PRINT "unreachable"    →   (removed — after GOTO)
L0:                      →   L0:
```

Both passes run in a fixed-point loop until no more changes occur.

---

### Phase 6 — Code Generation (`src/codegen.py`)

**Input:** `List[TACInstruction]` (optimized)  
**Output:** `List[Tuple]` (AVM bytecode) + `.avm` file

#### Design
TAC maps directly to AVM bytecode tuples. The code generator translates each TAC instruction to one or more bytecode instructions. Values are loaded onto a stack before use.

```
TAC:  result = arg1                  →  LOAD arg1_value
                                        STORE result

TAC:  result = arg1 op arg2          →  LOAD arg1_value
                                        LOAD arg2_value
                                        COMPARE op
                                        STORE result

TAC:  IF_FALSE t0 GOTO L1            →  LOAD_VAR t0
                                        IF_FALSE L1
```

Bytecode is serialized to a `.avm` file using Python's `pickle` module.

---

### AVM — AdventureScript Virtual Machine (`src/avm.py`)

**Input:** `.avm` bytecode file or bytecode list  
**Output:** Interactive terminal game

#### Execution Model
- **Stack-based:** values are pushed/popped for expressions
- **PC register:** program counter walks through bytecode list
- **Label map:** pre-indexed `{label_name: bytecode_index}` for O(1) jumps

#### Two-Phase Execution

**Phase A — World Build:**  
Executes `DEFINE_ROOM`, `SET_DESC`, `ADD_EXIT`, `DEFINE_ITEM` instructions to populate the game world. All other instructions skipped.

**Phase B — Game Loop:**  
Interactive read-eval-print loop. Player types commands; AVM dispatches to handlers. `USE <item>` jumps to the item's `USE_<name>` label and executes its bytecode block.

---

## 3. CLI Interface (`compiler.py`)

```
python compiler.py <input.adv>           # compile + run immediately
python compiler.py <input.adv> -o <out> # compile to .avm file
python compiler.py <input.adv> --debug  # show all IR stages
python compiler.py --interactive         # REPL mode
```

**--debug output includes:**
1. Full token table (Phase 1)
2. AST tree (Phase 2)
3. Symbol table with scopes (Phase 3)
4. TAC instructions (Phase 4)
5. Optimizer report with before/after (Phase 5)
6. AVM bytecode listing (Phase 6)

---

## 4. File Structure

```
AdventureScript/
├── compiler.py              # CLI entry point — ties all phases together
├── README.md                # Setup and usage
│
├── src/
│   ├── __init__.py          # Package exports
│   ├── lexer.py             # Phase 1 — Lexical Analysis
│   ├── ast_nodes.py         # AST node dataclasses
│   ├── parser.py            # Phase 2 — Syntax Analysis
│   ├── semantic.py          # Phase 3 — Semantic Analysis
│   ├── ir_generator.py      # Phase 4 — TAC IR Generation
│   ├── optimizer.py         # Phase 5 — Optimization
│   ├── codegen.py           # Phase 6 — Code Generation
│   └── avm.py               # AdventureScript Virtual Machine
│
├── tests/
│   ├── test1_basic_room.adv        # ROOM + EXIT basics
│   ├── test2_items.adv             # ITEM + ON USE
│   ├── test3_conditionals.adv      # IF/THEN/ELSE
│   ├── test4_puzzle.adv            # Multi-room + item gates
│   └── test5_full_game.adv        # Full adventure game
│
├── output/                  # Generated .avm bytecode files
└── docs/
    ├── language_reference.md        # This manual's companion
    └── compiler_architecture.md    # This document
```

---

## 5. Design Decisions

| Decision | Rationale |
|----------|-----------|
| Recursive Descent Parser | Simple to write by hand, easy to debug, matches LL(1) grammar |
| TAC as IR | Industry-standard, easy to optimize, maps cleanly to bytecode |
| Pickle for .avm serialization | Portable, zero-dependency, fast for Python objects |
| Two-pass semantic analysis | Allows forward references (room exits to later-defined rooms) |
| Fixed-point optimization loop | Ensures all chained optimizations are applied completely |
| Stack-based AVM | Simple to implement, matches bytecode generation naturally |