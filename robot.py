DIRECTIONS = ['N', 'E', 'S', 'W']

MOVES = {
    'N': (0, 1),
    'E': (1, 0),
    'S': (0, -1),
    'W': (-1, 0),
}

GRID_SIZE = 10


class Robot:
    def __init__(self):
        self.x = 0
        self.y = 0
        self.dir_index = 0  # North

    def turn_left(self):
        self.dir_index = (self.dir_index - 1) % 4

    def turn_right(self):
        self.dir_index = (self.dir_index + 1) % 4

    def move(self):
        dx, dy = MOVES[DIRECTIONS[self.dir_index]]
        new_x = self.x + dx
        new_y = self.y + dy
        if 0 <= new_x < GRID_SIZE and 0 <= new_y < GRID_SIZE:
            self.x = new_x
            self.y = new_y

    def report(self):
        return f"{self.x} {self.y} {DIRECTIONS[self.dir_index]}"


def run(commands):
    robot = None
    output = []
    for cmd in commands:
        cmd = cmd.strip().upper()
        if cmd == 'CREATE':
            robot = Robot()
        elif robot is None:
            continue
        elif cmd == 'MOVE':
            robot.move()
        elif cmd == 'LEFT':
            robot.turn_left()
        elif cmd == 'RIGHT':
            robot.turn_right()
        elif cmd == 'REPORT':
            output.append(robot.report())
    return output


if __name__ == '__main__':
    import sys
    commands = sys.stdin.read().split(',') if not sys.stdin.isatty() else []
    for line in run(commands):
        print(line)
