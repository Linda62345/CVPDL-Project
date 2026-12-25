"""Uniform-density rotational-solid moments, integrated over a linear profile.

Gauss-Legendre integrates the required quartic polynomials exactly to numerical
precision. Mass remains an input prior; this does not infer real material.
"""
import numpy as np

def lathe_mass_properties(profile,mass):
 p=np.asarray(profile,float)
 if mass<=0 or p.ndim!=2 or p.shape[1]!=2 or len(p)<2 or not np.isfinite(p).all() or np.any(p[:,0]<0) or np.any(np.diff(p[:,1])<=0):raise ValueError('Positive mass and strictly ascending valid profile required')
 nodes,weights=np.polynomial.legendre.leggauss(3);V=Mz=Z2=R4=0.
 for (r0,z0),(r1,z1) in zip(p,p[1:]):
  u=(nodes+1)/2;z=z0+u*(z1-z0);r=r0+u*(r1-r0);w=weights*(z1-z0)/2
  V+=np.pi*np.sum(w*r*r);Mz+=np.pi*np.sum(w*z*r*r);Z2+=np.pi*np.sum(w*z*z*r*r);R4+=np.pi*np.sum(w*r**4)
 if V<=0:raise ValueError('Zero volume')
 c=Mz/V;rho=mass/V;Izz=rho*R4/2;Ixx=rho*(R4/4+Z2-V*c*c)
 return dict(center_of_mass_local=[0.,0.,float(c)],inertia_diagonal=[float(Ixx),float(Ixx),float(Izz)],volume_m3=float(V),effective_density_kg_m3=float(rho),mass_properties_method='Uniform rotational solid; exact polynomial quadrature; material remains prior')

def annotate_mass_properties(world):
 import copy
 w=copy.deepcopy(world)
 for o in w['objects']:
  if o['shape']=='lathe' and o['mass']>0:o.update(lathe_mass_properties(o['profile'],o['mass']))
 return w
