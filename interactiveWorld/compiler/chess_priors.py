"""Class-conditioned shape completion, not recovery of invisible photo geometry.

All profiles are category priors. Image-derived positions, scale and color remain
unchanged. Predictions must bind to the exact input mask hash.
"""
import copy, hashlib
from pathlib import Path
import numpy as np
from .multibody_scene import lathe_collision

# (height fraction, radius fraction of observed maximum width/2)
PROFILES = {
 'pawn': [(0,.92),(.07,1),(.13,.90),(.20,.65),(.28,.50),(.48,.30),(.61,.42),(.65,.55),(.70,.36),(.76,.57),(.86,.65),(.94,.50),(1,.12)],
 'rook': [(0,.95),(.07,1),(.14,.90),(.20,.70),(.65,.57),(.72,.80),(.80,.82),(.84,.98),(1,.98)],
 'bishop': [(0,.95),(.07,1),(.14,.87),(.22,.65),(.54,.30),(.63,.57),(.69,.62),(.74,.37),(.82,.60),(.90,.43),(.98,.12),(1,.08)],
 'queen': [(0,.95),(.07,1),(.14,.87),(.23,.65),(.55,.31),(.64,.62),(.71,.66),(.77,.42),(.89,.75),(.94,.75),(.96,.25),(1,.17)],
 'king': [(0,.95),(.07,1),(.14,.87),(.23,.65),(.55,.33),(.64,.62),(.72,.62),(.80,.40),(.85,.52),(.88,.35),(.94,.35),(1,.12)],
 # Rotational proxy for collision only; head appearance remains an approximation.
 'knight': [(0,.95),(.07,1),(.15,.85),(.25,.63),(.42,.45),(.60,.48),(.75,.60),(.88,.52),(1,.25)],
}

def complete_piece(obj,prediction,root):
 o=copy.deepcopy(obj)
 actual=hashlib.sha256((Path(root)/o['source_mask']).read_bytes()).hexdigest()
 if prediction['mask_sha256'] != actual:raise ValueError('Piece prediction mask hash mismatch')
 p=prediction['prediction'];typ=p.get('piece_type','unknown')
 o['semantic_completion']={'prediction':p,'mask_sha256':actual,'category_prior':True,'manual_coordinates':False}
 if typ not in PROFILES or p.get('head_visible')!='yes':return o
 H=o['size'][2];R=o['size'][0]/2
 profile=[[max(.0006,r*R),(z-.5)*H] for z,r in PROFILES[typ]]
 volumes=[];centroids=[]
 for (a,z),(b,t) in zip(profile,profile[1:]):
  volumes.append(np.pi*(t-z)*(a*a+a*b+b*b)/3)
  centroids.append(z+(t-z)*(a*a+2*a*b+3*b*b)/(4*(a*a+a*b+b*b)))
 o.update(profile=profile,collision_parts=lathe_collision(profile),mass=max(.008,float(sum(volumes)*550)),center_of_mass_local=[0,0,float(np.average(centroids,weights=volumes))],piece_type=typ,
  appearance='VLM category plus shared rotational shape prior; observed scale/color/pose. Knight head and invisible details approximate.')
 from .mass_properties import lathe_mass_properties
 o.update(lathe_mass_properties(o['profile'],o['mass']))
 return o
