"""Shared bounded-domain concept bank; identical for every input photograph.

Roles describe geometry, not ground-truth class or physical parameters.
Unsupported fluids/reflections are detected for explicit rejection.
V19: table cushions/rails (role rail) are static boundaries, never dynamic objects.
"""
LABELS = {
    'ball': 'sphere', 'golf ball': 'sphere', 'tennis ball': 'sphere',
    'soccer ball': 'sphere', 'basketball': 'sphere', 'pendulum bob': 'sphere',
    'melon': 'sphere', 'cantaloupe': 'sphere',
    'billiard ball': 'sphere', 'pool ball': 'sphere', 'softball': 'sphere',  # V20: standard-size categories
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
    'hand': 'agent', 'cue stick': 'agent', 'golf club': 'agent',  # V20: pushers are observed, never simulated
    # V20 coverage: rigid, movable COCO 'things' at tabletop or vehicle scale, and COCO-stuff supports.
    # Chosen from the COCO taxonomy, not from any test photo.
    'car': 'rigid', 'bus': 'rigid', 'truck': 'rigid', 'train': 'rigid',
    'bottle': 'rigid', 'cup': 'rigid', 'wine glass': 'rigid', 'bowl': 'rigid', 'vase': 'rigid',
    'book': 'rigid', 'clock': 'rigid', 'scissors': 'rigid', 'laptop': 'rigid', 'cell phone': 'rigid',
    'remote': 'rigid', 'computer mouse': 'rigid', 'keyboard': 'rigid', 'suitcase': 'rigid', 'skateboard': 'rigid',
    'sports ball': 'sphere', 'apple': 'sphere', 'orange': 'sphere',
    'road': 'support', 'shelf': 'support', 'desk': 'support', 'counter': 'support', 'sand': 'support',
    'pavement': 'support', 'carpet': 'support', 'playing field': 'support', 'dirt': 'support',
}


# V20: COCO coverage names are a fallback vocabulary. The compiler uses them only when the
# domain bank above sees nothing of the same kind (objects / supports) in the photo.
COVERAGE = {'car', 'bus', 'truck', 'train', 'bottle', 'cup', 'wine glass', 'bowl', 'vase', 'book', 'clock',
            'scissors', 'laptop', 'cell phone', 'remote', 'computer mouse', 'keyboard', 'suitcase', 'skateboard',
            'sports ball', 'apple', 'orange', 'road', 'shelf', 'desk', 'counter', 'sand', 'pavement', 'carpet',
            'playing field', 'dirt'}

