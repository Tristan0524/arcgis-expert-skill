#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Network analysis tools for routing and service area computation.

Provides:
- Build network graph from line features (via networkx)
- Shortest path between origin and destination
- Closest facility finder
- Service area (isochrone) computation
"""

import logging
from typing import Dict, List, Optional, Tuple, Union

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import LineString, Point

logger = logging.getLogger(__name__)


# ==============================================================================
# Build network from lines
# ==============================================================================

def build_network_from_lines(
    lines_gdf: gpd.GeoDataFrame,
    weight_field: str = 'length'
) -> 'object':
    """
    Build a networkx graph from a GeoDataFrame of line features.

    Each line is decomposed into its start and end nodes, connected by an
    edge weighted by the specified field or computed length.

    Args:
        lines_gdf: GeoDataFrame with LineString geometries.
        weight_field: Attribute field for edge weights. If the field does not
                      exist, geometric length is used.

    Returns:
        A networkx.Graph object.
    """
    try:
        import networkx as nx

        G = nx.Graph()

        for idx, row in lines_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            # Get start and end coordinates
            coords = list(geom.coords)
            start = coords[0]
            end = coords[-1]

            # Compute weight
            if weight_field in lines_gdf.columns:
                weight = float(row[weight_field])
            else:
                weight = geom.length

            # Add edge
            G.add_edge(start, end, weight=weight, index=idx)

        logger.info(
            f"Network built: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges"
        )
        return G

    except ImportError:
        logger.error("networkx is required for network analysis")
        raise
    except Exception as e:
        logger.error(f"Build network failed: {e}")
        raise


# ==============================================================================
# Shortest path
# ==============================================================================

def shortest_path(
    network: 'object',
    origin: Tuple[float, float],
    destination: Tuple[float, float],
    weight: str = 'weight'
) -> Dict:
    """
    Find the shortest path between an origin and destination on the network.

    Snaps origin/destination to the nearest network node before routing.

    Args:
        network: A networkx.Graph (from build_network_from_lines).
        origin: (x, y) coordinates of the start point.
        destination: (x, y) coordinates of the end point.
        weight: Edge weight attribute name (default 'weight').

    Returns:
        Dict with keys: 'path' (list of node tuples), 'cost' (total cost),
        'geometry' (Shapely LineString of the path).
    """
    try:
        import networkx as nx

        # Snap to nearest nodes
        origin_node = _snap_to_nearest(network, origin)
        dest_node = _snap_to_nearest(network, destination)

        if origin_node is None or dest_node is None:
            raise ValueError("Could not snap origin/destination to network")

        # Compute shortest path
        path = nx.shortest_path(network, origin_node, dest_node, weight=weight)
        cost = nx.shortest_path_length(network, origin_node, dest_node, weight=weight)

        # Build geometry
        path_geom = LineString(path)

        result = {
            'path': path,
            'cost': float(cost),
            'geometry': path_geom,
        }

        logger.info(f"Shortest path: {len(path)} nodes, cost={cost:.4f}")
        return result

    except ImportError:
        logger.error("networkx is required for shortest path")
        raise
    except Exception as e:
        logger.error(f"Shortest path failed: {e}")
        raise


def _snap_to_nearest(graph, point: Tuple[float, float]) -> Optional[tuple]:
    """Snap a coordinate to the nearest node in the graph."""
    import networkx as nx

    if len(graph.nodes) == 0:
        return None

    min_dist = float('inf')
    nearest = None
    px, py = point

    for node in graph.nodes:
        nx_coord, ny_coord = node[0], node[1]
        dist = (px - nx_coord) ** 2 + (py - ny_coord) ** 2
        if dist < min_dist:
            min_dist = dist
            nearest = node

    return nearest


# ==============================================================================
# Closest facility
# ==============================================================================

def closest_facility(
    network: 'object',
    incidents: List[Tuple[float, float]],
    facilities: List[Tuple[float, float]],
    k: int = 1
) -> List[Dict]:
    """
    Find the closest facility (or top-k) for each incident point.

    Args:
        network: A networkx.Graph.
        incidents: List of (x, y) incident coordinates.
        facilities: List of (x, y) facility coordinates.
        k: Number of closest facilities to find per incident.

    Returns:
        List of dicts, one per incident. Each dict has key 'facilities'
        containing a list of {'facility_index', 'cost', 'path'} dicts.
    """
    try:
        import networkx as nx

        results = []

        # Pre-snap facility nodes
        facility_nodes = []
        for fac in facilities:
            node = _snap_to_nearest(network, fac)
            facility_nodes.append(node)

        for inc_idx, inc in enumerate(incidents):
            inc_node = _snap_to_nearest(network, inc)
            if inc_node is None:
                results.append({'incident_index': inc_idx, 'facilities': []})
                continue

            # Compute distances to all facilities
            distances = []
            for fac_idx, fac_node in enumerate(facility_nodes):
                if fac_node is None:
                    continue
                try:
                    cost = nx.shortest_path_length(
                        network, inc_node, fac_node, weight='weight'
                    )
                    distances.append((fac_idx, cost))
                except nx.NetworkXNoPath:
                    continue

            # Sort by cost and take top-k
            distances.sort(key=lambda x: x[1])
            top_k = distances[:k]

            fac_results = []
            for fac_idx, cost in top_k:
                fac_node = facility_nodes[fac_idx]
                try:
                    path = nx.shortest_path(
                        network, inc_node, fac_node, weight='weight'
                    )
                except Exception:
                    path = []

                fac_results.append({
                    'facility_index': fac_idx,
                    'cost': float(cost),
                    'path': path,
                })

            results.append({
                'incident_index': inc_idx,
                'facilities': fac_results,
            })

        logger.info(
            f"Closest facility: {len(incidents)} incidents, "
            f"{len(facilities)} facilities, k={k}"
        )
        return results

    except ImportError:
        logger.error("networkx is required for closest facility analysis")
        raise
    except Exception as e:
        logger.error(f"Closest facility failed: {e}")
        raise


# ==============================================================================
# Service area
# ==============================================================================

def service_area(
    network: 'object',
    center: Tuple[float, float],
    max_cost: float,
    cost_field: str = 'weight'
) -> Dict:
    """
    Compute the service area (reachable sub-network) from a center point.

    Args:
        network: A networkx.Graph.
        center: (x, y) centre coordinates.
        max_cost: Maximum travel cost (same units as edge weights).
        cost_field: Edge weight attribute name.

    Returns:
        Dict with keys: 'reachable_nodes' (list of node tuples),
        'reachable_edges' (list of edge tuples), 'total_cost',
        'geometry' (Shapely MultiPoint of reachable nodes).
    """
    try:
        import networkx as nx
        from shapely.geometry import MultiPoint

        center_node = _snap_to_nearest(network, center)
        if center_node is None:
            raise ValueError("Could not snap center to network")

        # Use single-source Dijkstra with cutoff
        distances = nx.single_source_dijkstra_path_length(
            network, center_node, cutoff=max_cost, weight=cost_field
        )

        reachable_nodes = list(distances.keys())
        total_cost = sum(distances.values())

        # Collect reachable edges
        reachable_edges = []
        for u, v, data in network.edges(data=True):
            if u in distances and v in distances:
                reachable_edges.append((u, v))

        # Build geometry
        geom = MultiPoint([Point(n[0], n[1]) for n in reachable_nodes])

        result = {
            'reachable_nodes': reachable_nodes,
            'reachable_edges': reachable_edges,
            'total_cost': float(total_cost),
            'node_count': len(reachable_nodes),
            'geometry': geom,
        }

        logger.info(
            f"Service area from center: {len(reachable_nodes)} nodes reachable "
            f"(max_cost={max_cost})"
        )
        return result

    except ImportError:
        logger.error("networkx is required for service area analysis")
        raise
    except Exception as e:
        logger.error(f"Service area failed: {e}")
        raise
