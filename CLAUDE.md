# CLAUDE.md

This file provides guidance for AI assistants working in this repository.

## Repository Overview

This is a **coding challenge / interview preparation repository** for a **Toy Robot** problem. Currently it contains only a requirements and design document — no implementation exists yet.

## Repository Structure

```
test_repo/
├── CLAUDE.md          # This file
└── requirements.md    # Problem specification and design notes
```

## The Problem: Toy Robot

### Problem Summary

Simulate a robot navigating a 10x10 grid. The robot starts at position `(0, 0)` facing North. It accepts commands and reports its position.

### Commands

| Command  | Description                                      |
|----------|--------------------------------------------------|
| `CREATE` | Initialize the robot at (0, 0) facing North      |
| `MOVE`   | Advance one step in the current facing direction |
| `LEFT`   | Rotate 90° counter-clockwise                     |
| `RIGHT`  | Rotate 90° clockwise                             |
| `REPORT` | Output current position and direction as `x y D` |

### Constraints

- Grid: 10×10 (valid positions: x ∈ [0,9], y ∈ [0,9])
- Movement that would take the robot off the grid should be ignored (do not throw)
- Invalid or unrecognized commands should be ignored gracefully

### Example

```
Input:  CREATE, MOVE, LEFT, MOVE, REPORT
Output: "0 1 W"
```

Trace: Start at (0,0,N) → MOVE → (0,1,N) → LEFT → (0,1,W) → MOVE → (0,0? No — moving West from x=0 is out of bounds... wait, re-check)
Actually: MOVE from (0,1,W) → x decreases → (−1,1) → out of bounds → ignore? The expected output `0 1 W` suggests the second MOVE is ignored.

## Intended Design

### Data Structures

```python
# Direction enum (ordered for index-based rotation)
Direction = [N, E, S, W]   # clockwise order

# Position
position = (x, y)

# Robot
class Robot:
    position: (x, y)
    direction: Direction
```

### Key Methods

```python
def turn_left():
    # counter-clockwise: subtract index by 1 (mod 4)
    # N->W, W->S, S->E, E->N
    direction = directions[(directions.index(direction) - 1) % 4]

def turn_right():
    # clockwise: add index by 1 (mod 4)
    # N->E, E->S, S->W, W->N
    direction = directions[(directions.index(direction) + 1) % 4]

def move():
    # Advance one step; ignore if out of bounds

def report():
    # Return "x y DIRECTION"
```

### Direction Transition Reference

```
N → LEFT  → W       N → RIGHT → E
E → LEFT  → N       E → RIGHT → S
S → LEFT  → E       S → RIGHT → W
W → LEFT  → S       W → RIGHT → N
```

**Implementation tip from requirements.md:** Use the index of the direction in a list to implement rotation cleanly (modulo arithmetic), rather than chaining if/elif.

## Development Conventions (to follow when implementing)

Since no language has been chosen yet, follow these general conventions when implementing:

- **Object-oriented design**: Encapsulate state in a `Robot` class
- **Defensive programming**: Ignore out-of-bounds moves and invalid commands — never raise/throw for them
- **Pure functions where possible**: `turn_left`, `turn_right`, `report` have no side effects beyond state change
- **No global state**: Robot state lives in the object, not module-level variables

## What Needs to Be Built

1. `Robot` class with `CREATE`, `MOVE`, `LEFT`, `RIGHT`, `REPORT` logic
2. A command parser/runner that reads a list of commands and dispatches to the Robot
3. Test suite covering:
   - Basic movement in all 4 directions
   - Rotation (left and right) from all starting directions
   - Out-of-bounds movement is ignored (all 4 edges)
   - REPORT format is correct (`"x y DIRECTION"`)
   - The example case: `CREATE, MOVE, LEFT, MOVE, REPORT` → `"0 1 W"`

## Git Workflow

- **Main development branch**: `master` (local) / `main` (remote origin)
- **Feature branches**: Use `claude/<description>` naming convention (as seen in current setup)
- Commit messages should be short and descriptive (e.g., `add requirements.md`)
- Push with: `git push -u origin <branch-name>`

## Notes for AI Assistants

- The `requirements.md` is a living design document — update it as requirements are clarified
- No build system, linter, or test runner is configured yet; set one up appropriate to the chosen language
- When implementing, refer to the direction-index trick noted in `requirements.md` for clean rotation logic
- The expected test case output `"0 1 W"` implies out-of-bounds moves are silently ignored (not errors)
