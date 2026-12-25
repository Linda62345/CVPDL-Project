"""Shared bounded-domain concept bank; identical for every input photograph.

Roles describe geometry, not ground-truth class or physical parameters.
Unsupported fluids/reflections are detected for explicit rejection.
Table cushions/rails (role rail) are static boundaries, never dynamic objects.
"""
LABELS = {
    'ball': 'sphere', 'golf ball': 'sphere', 'tennis ball': 'sphere',
    'soccer ball': 'sphere', 'basketball': 'sphere', 'pendulum bob': 'sphere',
    'melon': 'sphere', 'cantaloupe': 'sphere',
    'red block': 'rigid', 'wooden block': 'rigid', 'domino': 'rigid',
    'toy car': 'rigid', 'chess piece': 'lathe',
    'white chess piece': 'lathe', 'black chess piece': 'lathe',
    'chess pawn': 'lathe', 'chess rook': 'lathe', 'chess knight': 'lathe',
    'chess bishop': 'lathe', 'chess queen': 'lathe', 'chess king': 'lathe',
    'rubber duck': 'rigid', 'pendulum stand': 'fixture',
    'string': 'rope', 'chain': 'rope', 'chessboard': 'board',
    'chessboard top surface': 'board_top', 'chessboard frame': 'board_frame',
    'cutting board': 'board', 'table': 'support', 'floor': 'support',
    'ground': 'support', 'grass': 'support', 'map': 'support',
    'arch': 'structure', 'arch made of dominoes': 'structure',
    'bridge made of blocks': 'structure', 'stacked dominoes': 'structure',
    'domino arch': 'structure', 'water surface': 'water', 'water': 'water', 'reflection': 'reflection',
    'billiard table cushion': 'rail', 'pool table rail': 'rail',
}
