"""
maze_generator.py
Procedural maze generation using recursive backtracking (iterative DFS).
After carving corridors, random open rooms are punched into the maze
so the layout has a mix of tight corridors and larger open spaces.

The grid is a 2D list of ints. For R rooms tall and C rooms wide the
grid size is (2R+1) x (2C+1). Odd row/col cells are rooms, even cells
are walls or passages carved between rooms.
"""

import random

# Variable declarations (module-level)
WALL       = 0
FLOOR      = 0
BATTERY    = 0
EXIT_CELL  = 0
START_CELL = 0

# Cell type constants
WALL       = 0
FLOOR      = 1
BATTERY    = 2
EXIT_CELL  = 3
START_CELL = 4


def generate_maze(rooms_wide, rooms_tall, battery_count=5, seed=None):
    """Build a random maze with open rooms and place items inside it.

    Args:
        rooms_wide:    number of rooms across
        rooms_tall:    number of rooms down
        battery_count: how many battery pickups to scatter
        seed:          optional RNG seed for reproducibility

    Returns:
        grid, start_pos, exit_pos, battery_positions
    """

    # Variable declarations
    grid_height       = 0
    grid_width        = 0
    grid              = None
    visited           = None
    stack             = None
    directions        = None
    gr                = 0
    gc                = 0
    cur_row           = 0
    cur_col           = 0
    neighbours        = None
    dr                = 0
    dc                = 0
    nr                = 0
    nc                = 0
    next_row          = 0
    next_col          = 0
    cur_gr            = 0
    cur_gc            = 0
    wall_gr           = 0
    wall_gc           = 0
    next_gr           = 0
    next_gc           = 0
    num_rooms         = 0
    room_w            = 0
    room_h            = 0
    top               = 0
    left              = 0
    r                 = 0
    c                 = 0
    start_pos         = None
    exit_pos          = None
    floor_cells       = None
    manhattan         = 0
    actual_count      = 0
    battery_positions = None
    br                = 0
    bc                = 0
    i                 = 0

    if seed is not None:
        random.seed(seed)
    # endif

    grid_height = 2 * rooms_tall + 1
    grid_width  = 2 * rooms_wide + 1

    # Start with every cell as a wall
    grid = [[WALL for _ in range(grid_width)] for _ in range(grid_height)]

    # Track which rooms have been visited during carving
    visited = [[False] * rooms_wide for _ in range(rooms_tall)]

    def room_to_grid(room_row, room_col):
        """Convert room coordinates to grid coordinates."""
        return (2 * room_row + 1, 2 * room_col + 1)

    # Carve the maze using iterative DFS (backtracking)
    stack = [(0, 0)]
    visited[0][0] = True
    gr, gc = room_to_grid(0, 0)
    grid[gr][gc] = FLOOR  # open starting room

    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # up, down, left, right

    while stack:
        cur_row, cur_col = stack[-1]

        # Collect unvisited neighbours
        neighbours = []
        for dr, dc in directions:
            nr, nc = cur_row + dr, cur_col + dc
            if 0 <= nr < rooms_tall and 0 <= nc < rooms_wide and not visited[nr][nc]:
                neighbours.append((nr, nc, dr, dc))
            # endif
        # endfor

        if neighbours:
            # Pick a random neighbour and carve a passage to it
            next_row, next_col, dr, dc = random.choice(neighbours)
            visited[next_row][next_col] = True

            # Remove the wall between current room and chosen neighbour
            cur_gr, cur_gc   = room_to_grid(cur_row, cur_col)
            wall_gr, wall_gc = cur_gr + dr, cur_gc + dc
            grid[wall_gr][wall_gc] = FLOOR

            # Open the neighbour room itself
            next_gr, next_gc = room_to_grid(next_row, next_col)
            grid[next_gr][next_gc] = FLOOR

            stack.append((next_row, next_col))
        else:
            stack.pop()  # backtrack
        # endif
    # endwhile

    # Carve open rooms to break up the corridor feel.
    # We pick random spots and clear rectangular areas of walls,
    # making sure to stay away from the outer border.
    num_rooms = max(1, (rooms_wide * rooms_tall) // 12)
    for _ in range(num_rooms):
        # Random room size (in grid cells, not room coords)
        room_w = random.randint(3, 5)
        room_h = random.randint(3, 5)

        # Random top-left corner, kept away from the grid edges
        top  = random.randint(2, grid_height - room_h - 2)
        left = random.randint(2, grid_width  - room_w - 2)

        for r in range(top, top + room_h):
            for c in range(left, left + room_w):
                # Only clear interior walls; leave the outer boundary intact
                if 1 <= r < grid_height - 1 and 1 <= c < grid_width - 1:
                    if grid[r][c] == WALL:
                        grid[r][c] = FLOOR
                    # endif
                # endif
            # endfor
        # endfor
    # endfor

    # Place start and exit
    start_pos = room_to_grid(0, 0)
    exit_pos  = room_to_grid(rooms_tall - 1, rooms_wide - 1)

    grid[start_pos[0]][start_pos[1]] = START_CELL
    grid[exit_pos[0]][exit_pos[1]]   = EXIT_CELL

    # Place batteries on floor cells away from the start
    floor_cells = []
    for r in range(grid_height):
        for c in range(grid_width):
            if grid[r][c] == FLOOR:
                manhattan = abs(r - start_pos[0]) + abs(c - start_pos[1])
                if manhattan > 6:  # not right next to spawn
                    floor_cells.append((r, c))
                # endif
            # endif
        # endfor
    # endfor

    random.shuffle(floor_cells)
    actual_count = min(battery_count, len(floor_cells))
    battery_positions = []

    for i in range(actual_count):
        br, bc = floor_cells[i]
        grid[br][bc] = BATTERY
        battery_positions.append((br, bc))
    # endfor

    return grid, start_pos, exit_pos, battery_positions
