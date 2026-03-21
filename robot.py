class Robot:
    DIRECTIONS = ['N', 'E', 'S', 'W']

    def __init__(self):
        self.x = 0
        self.y = 0
        self.direction_index = 0  # Start facing North
        self.created = False

    def create(self):
        self.x = 0
        self.y = 0
        self.direction_index = 0
        self.created = True
        return "Robot created at (0, 0) facing North."

    def move(self):
        if not self.created:
            return "Robot not created. Use CREATE first."
        dx, dy = {
            'N': (0, 1),
            'E': (1, 0),
            'S': (0, -1),
            'W': (-1, 0),
        }[self.direction]
        new_x = self.x + dx
        new_y = self.y + dy
        if not (0 <= new_x <= 9 and 0 <= new_y <= 9):
            return "Move blocked: out of bounds."
        self.x, self.y = new_x, new_y
        return f"Moved to ({self.x}, {self.y}) facing {self.direction}."

    def turn_left(self):
        if not self.created:
            return "Robot not created. Use CREATE first."
        self.direction_index = (self.direction_index - 1) % 4
        return f"Turned left. Now facing {self.direction}."

    def turn_right(self):
        if not self.created:
            return "Robot not created. Use CREATE first."
        self.direction_index = (self.direction_index + 1) % 4
        return f"Turned right. Now facing {self.direction}."

    def report(self):
        if not self.created:
            return "Robot not created. Use CREATE first."
        return f"{self.x} {self.y} {self.direction}"

    @property
    def direction(self):
        return self.DIRECTIONS[self.direction_index]
