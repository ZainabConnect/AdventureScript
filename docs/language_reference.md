# AdventureScript Language Reference Manual

**Version:** 1.0  
**Team:** Zainab (23K0796) · Usman Siddiqui (23K0922) · Muhammad Zubair Sheikh (23K0759)  
**Course:** Compiler Construction · Semester Project

---

## 1. Overview

AdventureScript is a domain-specific language (DSL) for authoring terminal-based text adventure games inspired by classic 8-bit interactive fiction. It compiles to bytecode executed by the AdventureScript Virtual Machine (AVM).

### Design Goals
- Human-readable, English-like syntax
- No boilerplate — game authors write worlds, not infrastructure
- Full compiler pipeline: Lexer → Parser → Semantic → IR → Optimizer → CodeGen → AVM

---

## 2. Lexical Grammar

### 2.1 Keywords

| Keyword | Purpose |
|---------|---------|
| `ROOM` | Begin a room block |
| `ITEM` | Begin an item block |
| `END` | Close a ROOM, ITEM, or IF block |
| `DESCRIPTION` | Set description text |
| `EXIT` | Declare a room exit |
| `ON` | Prefix for event handler |
| `USE` | Specifies USE event |
| `IF` | Begin conditional |
| `THEN` | Separates condition from body |
| `ELSE` | Alternative branch |
| `PRINT` | Output a message |
| `MOVE` | Move player in a direction |
| `TAKE` | Player picks up an item |
| `DROP` | Player drops an item |
| `LOOK` | Describe current room |
| `TALK` | Talk to a character |
| `PLAYER` | Reference the player object |
| `AND` | Logical conjunction |
| `OR` | Logical disjunction |
| `NOT` | Logical negation |

### 2.2 Identifiers
```
identifier ::= [a-zA-Z_][a-zA-Z0-9_]*
```
Examples: `dark_forest`, `rusty_key`, `castle_gate`

### 2.3 Literals

| Type    | Pattern     | Example            |
|---------|-------------|--------------------|
| String  | `"[^"]*"`   | `"A dark dungeon."` |
| Integer | `[0-9]+`    | `42`, `100`        |
| Boolean | true\|false | `true`, `false`    |

### 2.4 Operators

| Symbol | Token   | Meaning            |
|--------|---------|--------------------|
| `=`    | ASSIGN  | Assignment         |
| `=>`   | ARROW   | Exit direction map |
| `==`   | COMPARE | Equality           |
| `!=`   | COMPARE | Inequality         |
| `<` `>` `<=` `>=` | COMPARE | Numeric comparison |
| `:`    | COLON   | Block separator    |
| `.`    | DOT     | Member access      |

### 2.5 Comments
```
# This is a single-line comment
```

---

## 3. Syntax Specification (EBNF/CFG)

```
<program>     ::= <declaration>* EOF

<declaration> ::= <room_decl> | <item_decl> | <if_stmt> | <stmt>

<room_decl>   ::= ROOM <id> NEWLINE
                    ( DESCRIPTION <string> NEWLINE )?
                    ( EXIT <id> ARROW <id> NEWLINE )*
                    <stmt>*
                  END

<item_decl>   ::= ITEM <id> NEWLINE
                    ( DESCRIPTION <string> NEWLINE )?
                    ( ON USE COLON <stmt> )?
                  END

<if_stmt>     ::= IF <expr> THEN NEWLINE
                    <stmt>*
                  ( ELSE NEWLINE <stmt>* )?
                  END

<stmt>        ::= <print_stmt> | <assign_stmt> | <move_stmt>
                | <take_stmt>  | <drop_stmt>   | <look_stmt>
                | <talk_stmt>  | <if_stmt>

<print_stmt>  ::= PRINT ( <string> | <expr> ) NEWLINE
<assign_stmt> ::= <member_expr> ASSIGN <expr> NEWLINE
<move_stmt>   ::= MOVE <id> NEWLINE
<take_stmt>   ::= TAKE <id> NEWLINE
<drop_stmt>   ::= DROP <id> NEWLINE
<look_stmt>   ::= LOOK NEWLINE
<talk_stmt>   ::= TALK <id> NEWLINE

<expr>        ::= <or_expr>
<or_expr>     ::= <and_expr> ( OR <and_expr> )*
<and_expr>    ::= <not_expr> ( AND <not_expr> )*
<not_expr>    ::= NOT <not_expr> | <cmp_expr>
<cmp_expr>    ::= <primary> ( COMPARE <primary> )?
<primary>     ::= NUMBER | STRING | BOOLEAN | <member_expr> | <id>

<member_expr> ::= <id> DOT <id>
<id>          ::= IDENTIFIER | PLAYER
<string>      ::= '"' [^"]* '"'
<number>      ::= [0-9]+
<boolean>     ::= 'true' | 'false'
```

---

## 4. Language Constructs

### 4.1 ROOM Block
```
ROOM <name>
  DESCRIPTION "<text>"
  EXIT <direction> => <target_room>
END
```
**Example:**
```
ROOM dark_forest
  DESCRIPTION "Ancient trees tower over you."
  EXIT south => village_square
  EXIT north => cave_entrance
END
```

### 4.2 ITEM Block
```
ITEM <name>
  DESCRIPTION "<text>"
  ON USE: <statement>
END
```
**Example:**
```
ITEM lantern
  DESCRIPTION "A brass lantern with a flickering flame."
  ON USE: player.light = true
END
```

### 4.3 IF / THEN / ELSE / END
```
IF <condition> THEN
  <statements>
ELSE
  <statements>
END
```
**Example:**
```
IF player.light == false THEN
  PRINT "Too dark to proceed."
ELSE
  PRINT "The path is illuminated."
END
```

### 4.4 Player Variables

| Variable | Type | Default | Meaning |
|----------|------|---------|---------|
| `player.light` | bool | false | Whether player has light |
| `player.health` | int | 100 | Player health |
| `player.score` | int | 0 | Player score |
| `player.<any>` | any | false | Custom user-defined flag |

**Assignment:** `player.light = true`

---

## 5. Type System

| Type | Values | Used For |
|------|--------|---------|
| `bool` | `true`, `false` | Flags, conditions |
| `int` | integers | Scores, health |
| `string` | `"..."` | Descriptions, messages |
| `room_ref` | room name | Exit targets |

**Rules:**
- Assignment requires matching types
- Comparisons always produce `bool`
- `AND` / `OR` / `NOT` require `bool` operands

---

## 6. Memory Model

### Scope Hierarchy
```
Global Scope
  ├── Room declarations  (room_ref)
  ├── Item declarations  (string)
  ├── Player variables   (player.light, player.health ...)
  └── Room-Local Scopes
        └── Exit targets (direction → target_room)
```

### Allocation Strategy
- All variables in a flat dictionary at runtime
- Player variables prefixed `player.` to avoid collisions
- Rooms and items stored as named objects in AVM dicts
- No heap allocation; no function call stack

---

## 7. Error Handling

| Phase | Example Error |
|-------|--------------|
| Lexer | `[Lexer Error] Line 5, Col 12: Unexpected character '@'` |
| Parser | `[Parse Error] Line 8, Col 3: Expected 'END', got 'room'` |
| Semantic | `[Semantic Error] Line 12: Type mismatch: cannot assign 'int' to 'bool'` |
| Runtime | `"You can't go north from here."` (graceful message) |

---

## 8. Runtime Commands (Player Input)

| Command | Effect |
|---------|--------|
| `look` | Describe current room |
| `go <dir>` | Move in a direction |
| `take <item>` | Pick up an item |
| `drop <item>` | Drop an item |
| `use <item>` | Use an item (triggers ON USE) |
| `examine <item>` | Read item description |
| `inventory` | List carried items |
| `help` | Show command list |
| `quit` | Exit the game |