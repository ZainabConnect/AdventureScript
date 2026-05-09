# Team Reflection — AdventureScript Compiler
**Course:** Compiler Construction  
**Team:** Zainab (23K0796) · Usman Siddiqui (23K0922) · Muhammad Zubair Sheikh (23K0759)  
**Submission Date:** May 2026

---

## 1. Challenges Faced and Solutions

**Challenge 1: Grammar Ambiguity with the PLAYER Keyword**

One of our earliest and most frustrating bugs was that `player.light = true` — a perfectly valid AdventureScript statement — was failing to parse. The issue was that our lexer correctly classified `player` as a KEYWORD token (since PLAYER is reserved), but our parser's assignment-detection logic only checked for IDENTIFIER tokens before a dot. The parser therefore never recognized `player.light` as the start of a member-assignment statement and silently skipped it.

The solution required updating `_parse_stmt()` to accept both IDENTIFIER and KEYWORD tokens as the left side of a member expression, and updating `_parse_member_expr()` to consume either token type as the object name. This taught us an important lesson about the boundary between lexical and syntactic analysis — keyword classification must be consistent across all phases.

**Challenge 2: Items Not Appearing in Rooms**

During testing we discovered that items declared in the source file were globally registered but never placed into specific rooms. A player entering the Old Shop saw an empty room even though a lantern was defined in the program. The root cause was that our language had no syntax for specifying which items start in which room.

We solved this by adding an ITEMS clause to the ROOM block syntax (e.g., `ITEMS lantern ancient_map`), propagating it through all six compiler phases: adding ITEMS as a keyword in the lexer, parsing it in the parser, emitting a new PLACE_ITEM TAC instruction in the IR generator, translating it to bytecode in the code generator, and handling it during world-build in the AVM. This end-to-end change reinforced how a single language feature touches every compiler phase.

**Challenge 3: Double Program Counter Increment in the AVM**

When the player used an item (e.g., USE lantern), the ON USE bytecode block executed but assignments had no effect — `player.light` stayed false. Tracing the bug revealed the program counter was incremented twice: once inside `_execute_instr()` and once in `_execute_block()` that called it. Every instruction was effectively skipped, so the STORE instruction never ran.

The fix was to remove `self.pc += 1` from `_execute_instr()` and let `_execute_block()` own PC management entirely. This is a classic systems bug — mutating shared state from two places — and debugging it deepened our understanding of virtual machine control flow.

---

## 2. What We Learned About Compiler Design

**Compilers are deeply interconnected systems.** Every change in one phase ripples through all the others. Adding the ITEMS clause meant touching the lexer, parser, IR generator, code generator, and AVM. We initially underestimated this coupling and had to re-examine every layer whenever we made a language change.

**Grammar design determines parser complexity.** Our first grammar draft had several ambiguities. Rewriting it carefully in EBNF notation before writing any parser code would have saved significant debugging time. We learned to think about parsing from the grammar down, not the code up.

**Intermediate representations make optimization tangible.** Before this project, Three-Address Code felt abstract. Once we had a concrete TAC listing, we could literally see the constant folding opportunity — two literal values being compared produce a known result at compile time, and the optimizer replaces the comparison with a direct assignment. Seeing optimization work on actual output made the theory real.

**Error messages are part of the language.** Our first lexer simply crashed on bad input. Our final compiler gives line and column numbers with every error. Writing good error messages forced us to think carefully about what the user was trying to express, not just what went wrong mechanically.

**Testing each phase independently saves hours.** We built self-test blocks at the bottom of each module. Running `python src/lexer.py` directly let us verify a phase in isolation before integrating it. When a bug appeared in the full pipeline, we could narrow it to a single file quickly.

---

## 3. Future Improvements

**Variable scoping per room.** Currently all player variables are global. Room-local variables that reset when the player leaves would enable puzzles whose state resets on revisit.

**NPC and dialogue system.** The TALK keyword is parsed and handled, but NPCs are not yet declarable. A future NPC block with SAY and ON TALK clauses would enable richer interactive fiction.

**Inventory capacity and item properties.** Items currently have no weight or quantity. Adding numeric properties and a carry limit would enable more complex puzzle design.

**Bytecode disassembler.** A formatted disassembler that labels each instruction, groups by room/item, and annotates jump targets would make generated code far easier to read and debug.

**Better optimization.** Our optimizer implements constant folding and dead code elimination. Copy propagation and common subexpression elimination would reduce bytecode further and provide richer before/after comparisons.

---

## 4. Individual Contributions

**Zainab (23K0796)** led language design and documentation. She wrote the complete EBNF grammar, designed token categories with regex patterns, produced the Language Reference Manual, created the handwritten DFA diagram and parse tree artifacts, and wrote test programs 3, 4, and 5. She was primarily responsible for debugging the semantic analyzer.

**Usman Siddiqui (23K0922)** implemented the core compiler pipeline. He wrote the Lexer (Phase 1), Recursive Descent Parser (Phase 2), and AST node definitions. He debugged the PLAYER keyword member expression issue, implemented the ITEMS clause feature across all six phases, integrated the CLI entry point, and formatted the --debug output.

**Muhammad Zubair Sheikh (23K0759)** implemented the back-end phases and virtual machine. He wrote the IR/TAC generator (Phase 4), optimizer (Phase 5), bytecode code generator (Phase 6), and the full AdventureScript Virtual Machine. He debugged the double program-counter increment bug and wrote test programs 1 and 2.

All three members participated in code review, integration testing across all five test programs, and preparation of the final project submission.
