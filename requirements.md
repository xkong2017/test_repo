# [Problem Name] - Requirements

## Problem Statement
[Write the problem in your own words as interviewer explains]

## Core Requirements
- [ ] Requirement 1 (clarified: [interviewer's answer])
- [ ] Requirement 2 (clarified: [interviewer's answer])
- [ ] Requirement 3

## Constraints
- Grid size: 10x10
- Commands: MOVE, LEFT, RIGHT, REPORT
- Start position: (0, 0) facing North

## Edge Cases to Handle
- Out of bounds movement
- Invalid commands
- [Ask: "What should happen if...?"]

## Test Cases
Input: CREATE, MOVE, LEFT, MOVE, REPORT
Expected: "0 1 W"



## Design Approach 
**Data Structure**
- Direction (N, E, S, W)
- Position (x, y)
- Robot class with (position, direction)

**Key Methods**
- 'turn_left()' - rotate direction counter-clockwise 
- 'turn_right()' - rotate direction clockwise 
- 'move()' - advance one step forward 
- 'report()' - return 'x, y, direction' 
Notes: 
when implementing the turn_left() method, leverage the index of direction in the direction list, which is clean to implement 

**Algorithm** 
Direction transitions:
N -> left -> W
N -> right -> E 
E -> left -> N 
E -> right -> S


