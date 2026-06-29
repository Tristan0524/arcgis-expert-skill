# 网络分析参考

> 涵盖路网构建、最短路径、最近设施、服务区分析等网络分析方法。
> 适用于农产品运输路径优化、农机调度、设施可达性分析等农业物流场景。

---

## 1. 路网构建

### 1.1 从线要素创建图

```python
import geopandas as gpd
import networkx as nx
from shapely.geometry import Point, LineString

# Load road network
roads = gpd.read_file("roads.shp", encoding='utf-8')

# Build graph from line features
G = nx.Graph()

for idx, row in roads.iterrows():
    geom = row.geometry
    coords = list(geom.coords)
    
    # Add start and end nodes
    start = coords[0]
    end = coords[-1]
    G.add_node(start, pos=start)
    G.add_node(end, pos=end)
    
    # Calculate edge weight (length in meters for projected CRS)
    length = geom.length  # meters if CRS is projected (EPSG:4527)
    
    # Add edge with attributes
    G.add_edge(start, end,
               weight=length,
               road_class=row.get('road_class', 'unknown'),
               speed_limit=row.get('speed', 60))

print(f"路网节点数: {G.number_of_nodes()}")
print(f"路网边数: {G.number_of_edges()}")
```

### 1.2 权重设置

| 权重类型 | 计算方式 | 适用场景 |
|---------|---------|----------|
| 距离 | 几何长度（米） | 最短距离路径 |
| 时间 | 长度 / 速度 | 最快路径 |
| 成本 | 距离 × 单位成本 | 运输成本优化 |

```python
# Add time-based weight (minutes)
for u, v, data in G.edges(data=True):
    speed_kmh = data.get('speed_limit', 40)
    distance_km = data['weight'] / 1000
    data['time_min'] = (distance_km / speed_kmh) * 60

# Add cost-based weight (yuan/km)
cost_per_km = {'highway': 0.5, 'primary': 0.8, 'secondary': 1.2}
for u, v, data in G.edges(data=True):
    road_cls = data.get('road_class', 'secondary')
    distance_km = data['weight'] / 1000
    data['cost'] = distance_km * cost_per_km.get(road_cls, 1.0)
```

---

## 2. 最短路径

### 2.1 Dijkstra vs A* 对比

| 算法 | 原理 | 速度 | 适用 |
|------|------|------|------|
| Dijkstra | 从起点向外等距扩展 | 较慢 | 单源最短路径 |
| A* | 启发式搜索（距离+估算） | 较快 | 点对点最短路径 |

```python
import networkx as nx

# Define start and end coordinates
origin = (x_start, y_start)
dest = (x_end, y_end)

# Find nearest graph nodes
origin_node = min(G.nodes(), key=lambda n: Point(n).distance(Point(origin)))
dest_node = min(G.nodes(), key=lambda n: Point(n).distance(Point(dest)))

# Dijkstra shortest path (by distance)
path = nx.shortest_path(G, origin_node, dest_node, weight='weight')
path_length = nx.shortest_path_length(G, origin_node, dest_node, weight='weight')
print(f"最短距离路径: {path_length/1000:.2f} km")

# A* shortest path (faster for point-to-point)
def heuristic(a, b):
    """Euclidean distance heuristic."""
    return ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5

path_astar = nx.astar_path(G, origin_node, dest_node, heuristic, weight='weight')

# Convert path to LineString for visualization
path_coords = list(path)
path_line = LineString(path_coords)

# Time-based shortest path
path_time = nx.shortest_path(G, origin_node, dest_node, weight='time_min')
path_time_min = nx.shortest_path_length(G, origin_node, dest_node, weight='time_min')
print(f"最快路径耗时: {path_time_min:.1f} 分钟")
```

---

## 3. 最近设施分析

```python
def find_nearest_facility(G, origin_node, facility_nodes, weight='weight'):
    """Find the nearest facility from a given origin."""
    best_node = None
    best_dist = float('inf')
    
    for fac_node in facility_nodes:
        try:
            dist = nx.shortest_path_length(G, origin_node, fac_node, weight=weight)
            if dist < best_dist:
                best_dist = dist
                best_node = fac_node
        except nx.NetworkXNoPath:
            continue
    
    return best_node, best_dist

# Find nearest grain depot for each farm
farms = gpd.read_file("farms.shp")
depots = gpd.read_file("grain_depots.shp")

# Map features to nearest graph nodes
depot_nodes = [min(G.nodes(), key=lambda n: Point(n).distance(p))
               for p in depots.geometry]

for idx, farm in farms.iterrows():
    farm_node = min(G.nodes(), key=lambda n: Point(n).distance(farm.geometry.centroid))
    nearest_depot, distance = find_nearest_facility(G, farm_node, depot_nodes)
    farms.loc[idx, 'nearest_depot_dist_m'] = distance
    farms.loc[idx, 'nearest_depot_node'] = str(nearest_depot)
```

---

## 4. 服务区分析

```python
def service_area(G, center_node, max_distance, weight='weight'):
    """Find all nodes reachable within max_distance from center."""
    reachable = {}
    for node in G.nodes():
        try:
            dist = nx.shortest_path_length(G, center_node, node, weight=weight)
            if dist <= max_distance:
                reachable[node] = dist
        except nx.NetworkXNoPath:
            continue
    return reachable

# 10km service area around grain depot
depot_node = min(G.nodes(), key=lambda n: Point(n).distance(depots.geometry.iloc[0]))
area_10km = service_area(G, depot_node, max_distance=10000)

print(f"10km服务范围内可达节点数: {len(area_10km)}")

# Visualize service area on map
import matplotlib.pyplot as plt
pos = {n: n for n in G.nodes()}
fig, ax = plt.subplots(figsize=(12, 10))
nx.draw(G, pos, ax=ax, node_size=1, edge_color='gray', alpha=0.3)
nx.draw_networkx_nodes(G, pos, nodelist=list(area_10km.keys()),
                       ax=ax, node_color='red', node_size=5)
plt.savefig("service_area.png", dpi=150)
```

---

## 5. 农业物流应用

```python
# Multi-stop route optimization (Traveling Salesman for delivery)
delivery_points = gpd.read_file("delivery_points.shp")

# Map delivery points to graph nodes
delivery_nodes = [min(G.nodes(), key=lambda n: Point(n).distance(p))
                  for p in delivery_points.geometry]

# Build distance matrix between all delivery points
dist_matrix = {}
for i, n1 in enumerate(delivery_nodes):
    for j, n2 in enumerate(delivery_nodes):
        if i != j:
            try:
                d = nx.shortest_path_length(G, n1, n2, weight='weight')
                dist_matrix[(i, j)] = d
            except nx.NetworkXNoPath:
                dist_matrix[(i, j)] = float('inf')

# Solve TSP with nearest neighbor heuristic
def nearest_neighbor_tsp(dist_matrix, n_points):
    """Simple nearest-neighbor heuristic for TSP."""
    visited = [0]
    total_dist = 0
    current = 0
    while len(visited) < n_points:
        nearest = min(
            (j for j in range(n_points) if j not in visited),
            key=lambda j: dist_matrix.get((current, j), float('inf'))
        )
        total_dist += dist_matrix[(current, nearest)]
        visited.append(nearest)
        current = nearest
    # Return to start
    total_dist += dist_matrix.get((current, 0), float('inf'))
    return visited, total_dist

route, total_distance = nearest_neighbor_tsp(dist_matrix, len(delivery_nodes))
print(f"最优配送路线总距离: {total_distance/1000:.2f} km")
```

---

## 6. 性能注意事项

| 路网规模 | 节点数 | 建议 |
|---------|--------|------|
| 小型 | < 1000 | networkx 直接计算 |
| 中型 | 1000-10000 | 使用 Dijkstra + 空间索引预筛 |
| 大型 | > 10000 | 使用 graph-tool 或 igraph（C++后端） |
| 超大型 | > 100000 | 分层路网（CH算法）、OSRM |

```python
# For large networks, use igraph for better performance
import igraph as ig

# Convert networkx to igraph
ig_graph = ig.Graph.from_networkx(G)
# igraph shortest path is significantly faster for large graphs
path = ig_graph.shortest_paths_dijkstra(source=0, target=100, weights='weight')
```
