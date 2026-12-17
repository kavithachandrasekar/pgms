#%%

import matplotlib.pyplot as plt
import matplotlib.cm as cm

import numpy as np
import math
import random
import json
import sys
from matplotlib.patches import Patch

from math import floor
import statistics


def min_span_1d(pts):
  """Minimum arc length containing all pts on a circle of circumference 1.
  Equivalent to 1 - largest_gap between consecutive sorted points (including wraparound gap)."""
  if len(pts) <= 1:
    return 0.0
  s = sorted(pts)
  gaps = [s[i+1] - s[i] for i in range(len(s) - 1)]
  gaps.append(1.0 - s[-1] + s[0])  # wraparound gap
  return 1.0 - max(gaps)


def bounding_box_areas(pe_list, x, y):
  """Compute bounding box area (dx * dy) for each PE using wraparound-aware extent."""
  num_pes = max(pe_list) + 1
  pe_xs = [[] for _ in range(num_pes)]
  pe_ys = [[] for _ in range(num_pes)]
  for i, pe in enumerate(pe_list):
    pe_xs[pe].append(x[i])
    pe_ys[pe].append(y[i])
  areas = []
  for pe in range(num_pes):
    if len(pe_xs[pe]) < 2:
      areas.append(0.0)
    else:
      dx = min_span_1d(pe_xs[pe])
      dy = min_span_1d(pe_ys[pe])
      areas.append(dx * dy)
  return areas


def render_on_ax(ax, xs, ys, pe_list, colors, highlight, three_d=False, zs=None):
  """Render PE assignments on ax. Uses imshow for regular 2D grids, scatter otherwise."""
  filtered = [(xs[i], ys[i], pe_list[i]) for i in range(len(xs)) if pe_list[i] in highlight]
  if not filtered:
    return
  fx, fy, fpe = zip(*filtered)

  if three_d and zs is not None:
    fz = [zs[i] for i in range(len(xs)) if pe_list[i] in highlight]
    ax.scatter(fx, fy, fz, c=[colors[pe] for pe in fpe], s=50)
    return

  # Try to render as a pixel-perfect grid using imshow
  xs_r = [round(v, 8) for v in fx]
  ys_r = [round(v, 8) for v in fy]
  unique_x = sorted(set(xs_r))
  unique_y = sorted(set(ys_r))

  if len(unique_x) * len(unique_y) == len(fx):
    x_idx = {v: i for i, v in enumerate(unique_x)}
    y_idx = {v: i for i, v in enumerate(unique_y)}
    img = np.zeros((len(unique_y), len(unique_x), 4))
    for xi, yi, pe in zip(xs_r, ys_r, fpe):
      img[y_idx[yi], x_idx[xi]] = colors[pe]
    ax.imshow(img, origin='lower', aspect='auto',
              extent=[min(unique_x), max(unique_x), min(unique_y), max(unique_y)],
              interpolation='nearest')
  else:
    # Fallback: scatter with square markers, size scaled to grid density
    n = len(fx)
    fig = ax.get_figure()
    ax_width_pts = fig.get_figwidth() / (2 if fig.get_figwidth() > 8 else 1) * 72 * 0.85
    point_size = max(1, (ax_width_pts / max(len(unique_x), 1)) ** 2)
    ax.scatter(fx, fy, c=[colors[pe] for pe in fpe], s=point_size, marker='s', linewidths=0)


def plot_pes(data_old_pe, data_new_pe, positions, mode, highlight, three_d=True, show='both'):
  num_colors = max(data_old_pe) + 1
  cmap = cm.get_cmap('tab20', num_colors) if num_colors <= 20 else cm.get_cmap('gist_ncar', num_colors)
  colors = [cmap((i % 3) * (num_colors // 3) + i // 3) for i in range(num_colors)]
  
  x = [pos[0] / max(max(pos[0] for pos in positions), .1) for pos in positions]
  y = [pos[1] / max(max(pos[1] for pos in positions), .1) for pos in positions]
  if three_d: z = [pos[2] / max(pos[2] for pos in positions) for pos in positions]

  # Compute bounding box metrics
  old_areas = bounding_box_areas(data_old_pe, x, y)
  new_areas = bounding_box_areas(data_new_pe, x, y)
  old_avg_bb = sum(old_areas) / len(old_areas)
  old_max_bb = max(old_areas)
  new_avg_bb = sum(new_areas) / len(new_areas)
  new_max_bb = max(new_areas)

  num_plots = 2 if show == 'both' else 1
  figsize = (12, 6) if show == 'both' else (6, 6)

  if three_d:
    fig, axs_temp = plt.subplots(1, num_plots, figsize=figsize, subplot_kw={'projection': '3d'})
  else:
    fig, axs_temp = plt.subplots(1, num_plots, figsize=figsize)

  axs = [axs_temp] if num_plots == 1 else axs_temp

  for ax in axs:
    ax.set_xticklabels([])
    ax.set_yticklabels([])
    if three_d: ax.set_zticklabels([])

  if show in ['old', 'both']:
    idx = 0
    render_on_ax(axs[idx], x, y, data_old_pe, colors, highlight, three_d, z if three_d else None)
    axs[idx].set_title(f'Before LB\nBB avg={old_avg_bb:.4f}  max={old_max_bb:.4f}', fontsize=10)

  if show in ['new', 'both']:
    idx = 1 if show == 'both' else 0
    render_on_ax(axs[idx], x, y, data_new_pe, colors, highlight, three_d, z if three_d else None)
    axs[idx].set_title(f'After LB\nBB avg={new_avg_bb:.4f}  max={new_max_bb:.4f}', fontsize=10)

  if show == 'old':
    axs[0].set_title(f'Before LB\nBB avg={old_avg_bb:.4f}  max={old_max_bb:.4f}', fontsize=10)

  plt.tight_layout()
  plt.show()

def plot(json_file, mode = 'PE', highlight = None, three_d=True, show='both'):
  """
  Plot PE/node mappings from JSON file.
  
  Parameters:
  - json_file: path to JSON file
  - mode: 'PE' or 'node' to plot PE or node mappings
  - highlight: list of PE/node IDs to highlight (None = show all)
  - three_d: whether to use 3D plots (auto-detected if not specified)
  - show: 'old', 'new', or 'both' to control which plots to display
  """
  with open(json_file, 'r') as f:
    data = json.load(f)
  
  objects = data['objData']
  data_old_pe = []
  data_new_pe = []
  positions = []
  old_nodes = []
  new_nodes = []
  num_nodes = data['n_nodes']
  
  print("Number of objects:", len(objects))
  print("Number of nodes:", num_nodes)
  
  for obj in objects:
    data_old_pe.append(objects[obj]['oldpe'])
    data_new_pe.append(objects[obj]['newpe'])
    pos = objects[obj].get('position', [])
    positions.append((pos[0] if len(pos) > 0 else 0.0,
                      pos[1] if len(pos) > 1 else 0.0,
                      pos[2] if len(pos) > 2 else 0.0))
    if (num_nodes == 1):
      old_nodes.append(0)
      new_nodes.append(0)
    else:
      old_nodes.append(floor(objects[obj]['oldpe'] / (num_nodes  - 1)))
      new_nodes.append(floor(objects[obj]['newpe'] / (num_nodes  - 1)))
    
  if highlight is None:
    highlight = list(range(max(data_old_pe) + 1))
  
  three_d = False
  for pos in positions:
    if len(pos) < 3:
      break
    if pos[2] != 0.0:
      three_d = True
      break

  if (mode == 'node'):
    plot_pes(old_nodes, new_nodes, positions, mode, highlight, three_d, show)
  else:
    plot_pes(data_old_pe, data_new_pe, positions, mode, highlight, three_d, show)
    
  print("Number of objects:", len(data_old_pe))
  print("Number of PEs:", max(data_old_pe) + 1)
  print("Number of nodes:", num_nodes)
  print("Number of migrations:", sum(1 for old_pe, new_pe in zip(data_old_pe, data_new_pe) if old_pe != new_pe))
  
  # compute load per pe
  num_pes = max(data_old_pe) + 1
  load_old = [0] * num_pes
  load_new = [0] * num_pes
  
  for obj in objects:
    load_old[objects[obj]['oldpe']] += objects[obj]['wallTime']
    load_new[objects[obj]['newpe']] += objects[obj]['wallTime']
    
  max_pe_old = load_old.index(max(load_old))
  max_pe_new = load_new.index(max(load_new))
  
  print("before LB: max load =", max(load_old), "avg load =", sum(load_old)/num_pes, "max load on PE", max_pe_old)
  print("after  LB: max load =", max(load_new), "avg load =", sum(load_new)/num_pes, "max load on PE", max_pe_new)
  
  # compute communication statistics
  if 'commData' in data:
    comm_data = data['commData']
    internal_comm_new = 0.0
    external_comm_new = 0.0
    
    # Build objID to PE mapping (use the JSON key directly as the object ID)
    obj_to_new_pe = {int(obj): objects[obj]['newpe'] for obj in objects}
    
    for comm in comm_data:
      sender_id = comm_data[comm]['sender_obj']['objID']
      receiver_id = comm_data[comm]['receiver_obj']['objID']
      msg_size = comm_data[comm]['msg_size']

      
      # New PE assignment
      if sender_id in obj_to_new_pe and receiver_id in obj_to_new_pe:
        if obj_to_new_pe[sender_id] == obj_to_new_pe[receiver_id]:
          internal_comm_new += msg_size
        else:
          external_comm_new += msg_size
    
    # Convert to MB
    internal_comm_new_mb = internal_comm_new / (1024.0 * 1024.0)
    external_comm_new_mb = external_comm_new / (1024.0 * 1024.0)
    
    print(f"\nCommunication (after LB):")
    print(f"  Internal: {internal_comm_new_mb:.5f} MB")
    print(f"  External: {external_comm_new_mb:.5f} MB")
    print(f"  Total:    {internal_comm_new_mb + external_comm_new_mb:.5f} MB")
  
  
  
# %%
plot("../diffusion_sim/lbdump.json", 'PE', highlight=None, show='both')


# %%
