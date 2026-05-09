"""
AdventureScript Compiler - AVM (AdventureScript Virtual Machine)
================================================================
Team: Zainab (23K0796), Usman Siddiqui (23K0922), Muhammad Zubair Sheikh (23K0759)

The AVM loads and executes .avm bytecode files produced by the compiler.
It runs a terminal-based, interactive text adventure game.

Architecture:
  - Stack-based execution engine
  - World state: rooms, items, exits stored in dicts
  - Player state: current room, inventory, variables
  - Game loop: read player command → dispatch → update state → print result

Usage (internal):
    avm = AVM()
    avm.load("output/game.avm")
    avm.run()
"""

import pickle
import sys
from typing import Any, Dict, List, Optional, Tuple


# ─────────────────────────────────────────────────────────────────────
# WORLD STATE STRUCTURES
# ─────────────────────────────────────────────────────────────────────

class Room:
    def __init__(self, name: str):
        self.name        = name
        self.description = ""
        self.exits:  Dict[str, str] = {}   # direction → room name
        self.items:  List[str]      = []


class Item:
    def __init__(self, name: str):
        self.name         = name
        self.description  = ""
        self.use_label:   Optional[str] = None   # bytecode label for ON USE


class Player:
    def __init__(self):
        self.location  = ""
        self.inventory: List[str]      = []
        self.variables: Dict[str, Any] = {
            "player.light":  False,
            "player.score":  0,
            "player.health": 100,
        }


# ─────────────────────────────────────────────────────────────────────
# AVM
# ─────────────────────────────────────────────────────────────────────

class AVM:
    """
    AdventureScript Virtual Machine.

    Execution model:
      - self.pc        : program counter (index into self.bytecode)
      - self.stack     : operand stack   (list used as stack)
      - self.variables : flat dict of all runtime variables
      - self.labels    : dict mapping label name → bytecode index
    """

    def __init__(self):
        self.bytecode: List[Tuple]     = []
        self.pc        = 0
        self.stack:    List[Any]       = []
        self.variables: Dict[str, Any] = {}

        # World
        self.rooms:  Dict[str, Room]  = {}
        self.items:  Dict[str, Item]  = {}
        self.player  = Player()
        self.labels: Dict[str, int]   = {}

        # Build phase tracking
        self._current_room: Optional[str] = None
        self._current_item: Optional[str] = None

    # ── Load ─────────────────────────────────────────────────────────

    def load(self, path: str):
        """Load a .avm bytecode file."""
        with open(path, "rb") as f:
            self.bytecode = pickle.load(f)
        self._index_labels()

    def load_bytecode(self, bytecode: List[Tuple]):
        """Load bytecode directly (used when compiling + running in one step)."""
        self.bytecode = bytecode
        self._index_labels()

    def _index_labels(self):
        """Pre-scan bytecode to build label → index map for fast jumps."""
        self.labels = {}
        for i, instr in enumerate(self.bytecode):
            if instr[0] == "LABEL":
                self.labels[instr[1]] = i

    # ── Run ──────────────────────────────────────────────────────────

    def run(self):
        """
        Two-phase execution:
          Phase A — world-building: execute DEFINE_ROOM, DEFINE_ITEM etc.
          Phase B — game loop: interactive play
        """
        self._execute_world_build()
        if not self.rooms:
            print("[AVM] No rooms defined. Cannot start game.")
            return

        # Set starting room to first defined room
        if not self.player.location:
            self.player.location = next(iter(self.rooms))

        self._print_banner()
        self._cmd_look()
        self._game_loop()

    # ── Phase A: World Build ─────────────────────────────────────────

    def _execute_world_build(self):
        """
        Execute all world-definition instructions sequentially.
        Non-definition instructions (IF_FALSE, GOTO, PRINT, etc.)
        are skipped during this phase — they belong to Phase B.
        """
        self.pc = 0
        while self.pc < len(self.bytecode):
            instr = self.bytecode[self.pc]
            op    = instr[0]

            if op == "DEFINE_ROOM":
                self._current_room = instr[1]
                self.rooms[instr[1]] = Room(instr[1])

            elif op == "SET_DESC":
                name, desc = instr[1], instr[2]
                if name in self.rooms:
                    self.rooms[name].description = desc
                elif name in self.items:
                    self.items[name].description = desc

            elif op == "ADD_EXIT":
                _, room, direction, target = instr
                if room in self.rooms:
                    self.rooms[room].exits[direction] = target

            elif op == "PLACE_ITEM":
                room_name = instr[1]
                item_name = instr[2]
                if room_name in self.rooms:
                    if item_name not in self.rooms[room_name].items:
                        self.rooms[room_name].items.append(item_name)

            elif op == "END_ROOM":
                self._current_room = None

            elif op == "DEFINE_ITEM":
                self._current_item = instr[1]
                self.items[instr[1]] = Item(instr[1])

            elif op == "LABEL":
                # Record USE labels for items
                label = instr[1]
                if label.startswith("USE_") and self._current_item:
                    self.items[self._current_item].use_label = label

            elif op == "END_ITEM":
                self._current_item = None

            elif op == "HALT":
                break

            # All other instructions (LOAD, STORE, PRINT, etc.)
            # are skipped during world-build — they run in game loop.
            self.pc += 1

    # ── Phase B: Game Loop ───────────────────────────────────────────

    def _game_loop(self):
        """Read-eval-print loop for interactive play."""
        while True:
            try:
                raw = input("\n> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nFarewell, adventurer!")
                break

            if not raw:
                continue

            parts = raw.split()
            cmd   = parts[0]
            args  = parts[1:]

            if cmd in ("quit", "exit", "q"):
                print("Farewell, adventurer!")
                break
            elif cmd in ("look", "l"):
                self._cmd_look()
            elif cmd in ("go", "move", "walk"):
                direction = args[0] if args else ""
                self._cmd_go(direction)
            elif cmd in ("take", "get", "pick"):
                item = args[0] if args else ""
                self._cmd_take(item)
            elif cmd in ("drop"):
                item = args[0] if args else ""
                self._cmd_drop(item)
            elif cmd in ("inventory", "inv", "i"):
                self._cmd_inventory()
            elif cmd in ("use"):
                item = args[0] if args else ""
                self._cmd_use(item)
            elif cmd in ("examine", "x", "inspect"):
                item = args[0] if args else ""
                self._cmd_examine(item)
            elif cmd in ("help", "?", "h"):
                self._cmd_help()
            else:
                print(f"I don't understand '{raw}'. Type HELP for commands.")

    # ── Built-in Commands ────────────────────────────────────────────

    def _cmd_look(self):
        room = self.rooms.get(self.player.location)
        if not room:
            print("You are in a void.")
            return
        print(f"\n=== {room.name.replace('_', ' ').upper()} ===")
        print(room.description)
        if room.exits:
            exits = ", ".join(f"{d.upper()} → {t}" for d, t in room.exits.items())
            print(f"Exits: {exits}")
        if room.items:
            items = ", ".join(room.items)
            print(f"You see: {items}")

    def _cmd_go(self, direction: str):
        if not direction:
            print("Go where? Specify a direction (north, south, east, west).")
            return
        room = self.rooms.get(self.player.location)
        if not room:
            return
        target = room.exits.get(direction)
        if not target:
            print(f"You can't go {direction} from here.")
            return
        if target not in self.rooms:
            print(f"The path leads to '{target}', but it hasn't been built yet.")
            return
        self.player.location = target
        print(f"You head {direction}...")
        self._cmd_look()

    def _cmd_take(self, item_name: str):
        if not item_name:
            print("Take what?")
            return
        room = self.rooms.get(self.player.location)
        if item_name not in room.items and item_name not in self.items:
            print(f"There's no '{item_name}' here.")
            return
        if item_name in self.player.inventory:
            print(f"You already have the {item_name}.")
            return
        self.player.inventory.append(item_name)
        if item_name in room.items:
            room.items.remove(item_name)
        print(f"You pick up the {item_name}.")

    def _cmd_drop(self, item_name: str):
        if not item_name:
            print("Drop what?")
            return
        if item_name not in self.player.inventory:
            print(f"You don't have a '{item_name}'.")
            return
        self.player.inventory.remove(item_name)
        room = self.rooms.get(self.player.location)
        if room:
            room.items.append(item_name)
        print(f"You drop the {item_name}.")

    def _cmd_inventory(self):
        if not self.player.inventory:
            print("You are carrying nothing.")
        else:
            print("You are carrying: " + ", ".join(self.player.inventory))

    def _cmd_use(self, item_name: str):
        if not item_name:
            print("Use what?")
            return
        if item_name not in self.player.inventory:
            print(f"You don't have a '{item_name}'.")
            return
        item = self.items.get(item_name)
        if not item:
            print(f"Nothing happens with the {item_name}.")
            return
        if item.use_label and item.use_label in self.labels:
            # Execute the ON USE bytecode block
            self._execute_block(self.labels[item.use_label] + 1)
        else:
            print(f"You use the {item_name}, but nothing happens.")

    def _cmd_examine(self, item_name: str):
        item = self.items.get(item_name)
        if item:
            print(item.description)
        else:
            room = self.rooms.get(self.player.location)
            if room and item_name == room.name:
                print(room.description)
            else:
                print(f"You don't see a '{item_name}' here.")

    def _cmd_help(self):
        print("""
  COMMANDS:
    look / l              — describe current room
    go <direction>        — move (north, south, east, west)
    take <item>           — pick up an item
    drop <item>           — drop an item
    inventory / i         — show what you're carrying
    use <item>            — use an item
    examine <item>        — examine an item closely
    quit                  — exit the game
""")

    # ── Bytecode Executor (for ON USE blocks) ────────────────────────

    def _execute_block(self, start_pc: int):
        """
        Execute a slice of bytecode starting at start_pc.
        Stops at END_ITEM, HALT, or another LABEL.
        """
        self.pc = start_pc
        while self.pc < len(self.bytecode):
            instr = self.bytecode[self.pc]
            op    = instr[0]

            if op in ("END_ITEM", "END_ROOM", "HALT"):
                break
            if op == "LABEL" and self.pc != start_pc:
                break

            self._execute_instr(instr)
            self.pc += 1

    def _execute_instr(self, instr: Tuple):
        """Execute a single runtime instruction."""
        op = instr[0]

        if op == "LOAD":
            self.stack.append(instr[1])

        elif op == "LOAD_VAR":
            name = instr[1]
            # Try direct key, then player-prefixed key, default False
            val = (self.variables.get(name)
                   or self.player.variables.get(name)
                   or self.variables.get(f'player.{name}')
                   or False)
            self.stack.append(val)

        elif op == "STORE":
            val  = self.stack.pop() if self.stack else None
            name = instr[1]
            # Normalise key: bytecode uses 'player.light', variables dict uses same
            self.variables[name] = val
            # Also write into player.variables so lookups via LOAD_VAR work
            self.player.variables[name] = val
            # Handle shorthand keys that might omit the 'player.' prefix
            if '.' not in name:
                self.player.variables[f'player.{name}'] = val

        elif op == "COMPARE":
            b   = self.stack.pop() if self.stack else None
            a   = self.stack.pop() if self.stack else None
            op2 = instr[1]
            result = self._compare(a, op2, b)
            self.stack.append(result)

        elif op == "IF_FALSE":
            cond = self.stack.pop() if self.stack else False
            if not cond:
                target = instr[1]
                if target in self.labels:
                    self.pc = self.labels[target]
                    return   # pc already set

        elif op == "GOTO":
            target = instr[1]
            if target in self.labels:
                self.pc = self.labels[target]
                return

        elif op == "PRINT":
            val = self.stack.pop() if self.stack else ""
            print(str(val))

        elif op == "MOVE":
            self._cmd_go(instr[1])

        elif op == "TAKE":
            self._cmd_take(instr[1])

        elif op == "DROP":
            self._cmd_drop(instr[1])

        elif op == "LOOK":
            self._cmd_look()

        elif op == "TALK":
            print(f"(There is no one named '{instr[1]}' here.)")

    def _compare(self, a: Any, op: str, b: Any) -> bool:
        try:
            if op == "==":  return a == b
            if op == "!=":  return a != b
            if op == "<":   return a < b
            if op == ">":   return a > b
            if op == "<=":  return a <= b
            if op == ">=":  return a >= b
            if op == "AND": return bool(a) and bool(b)
            if op == "OR":  return bool(a) or  bool(b)
        except TypeError:
            return False
        return False

    # ── Banner ───────────────────────────────────────────────────────

    def _print_banner(self):
        print("""
╔══════════════════════════════════════════╗
║      A D V E N T U R E S C R I P T      ║
║         8-Bit Adventure Engine           ║
╚══════════════════════════════════════════╝
  Type HELP for a list of commands.
""")