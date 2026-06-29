#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cartography and map visualization tools.

Provides:
- Choropleth map generation
- Graduated symbol maps
- Interactive web maps (via folium)
- Value classification (natural breaks, quantiles, etc.)
- Heatmap generation
"""

import os
import logging
from typing import Dict, List, Optional, Union

import geopandas as gpd
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


# ==============================================================================
# Choropleth map
# ==============================================================================

def plot_choropleth(
    gdf: gpd.GeoDataFrame,
    field: str,
    title: str,
    output_path: str,
    classification: str = 'quantiles',
    k: int = 5,
    cmap: str = 'YlOrRd'
) -> str:
    """
    Generate a choropleth map and save as a static image.

    Args:
        gdf: Input GeoDataFrame.
        field: Numeric field for colour classification.
        title: Map title.
        output_path: Output image path (.png or .jpg).
        classification: Classification method — 'quantiles', 'equal_interval',
                        'natural_breaks', 'std_mean'.
        k: Number of classes.
        cmap: Matplotlib colourmap name.

    Returns:
        Output image file path.
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        if field not in gdf.columns:
            raise ValueError(f"Field '{field}' not found in GeoDataFrame")

        fig, ax = plt.subplots(1, 1, figsize=(12, 10))

        # Choose classification scheme
        scheme_map = {
            'quantiles': 'quantiles',
            'equal_interval': 'equal_interval',
            'natural_breaks': 'fisher_jenks',
            'std_mean': 'std_mean',
        }
        scheme = scheme_map.get(classification, 'quantiles')

        try:
            gdf.plot(
                column=field, ax=ax,
                legend=True, scheme=scheme, k=k,
                cmap=cmap, edgecolor='gray', linewidth=0.5,
                legend_kwds={'loc': 'lower left', 'fontsize': 8}
            )
        except Exception:
            # Fallback if mapclassify not available
            gdf.plot(
                column=field, ax=ax,
                legend=True, cmap=cmap,
                edgecolor='gray', linewidth=0.5,
            )

        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_axis_off()

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close(fig)

        logger.info(f"Choropleth map -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Choropleth plot failed: {e}")
        raise


# ==============================================================================
# Graduated symbols
# ==============================================================================

def plot_graduated_symbols(
    gdf: gpd.GeoDataFrame,
    size_field: str,
    output_path: str,
    min_size: float = 10,
    max_size: float = 200
) -> str:
    """
    Generate a graduated symbol map with proportionally sized markers.

    Args:
        gdf: Input point GeoDataFrame.
        size_field: Numeric field controlling symbol size.
        output_path: Output image path.
        min_size: Minimum symbol size in points.
        max_size: Maximum symbol size in points.

    Returns:
        Output image file path.
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt

        if size_field not in gdf.columns:
            raise ValueError(f"Field '{size_field}' not found in GeoDataFrame")

        values = gdf[size_field].values.astype(float)
        v_min, v_max = np.nanmin(values), np.nanmax(values)

        if v_max == v_min:
            sizes = np.full_like(values, (min_size + max_size) / 2)
        else:
            sizes = min_size + (values - v_min) / (v_max - v_min) * (max_size - min_size)

        # Use centroids for point locations
        centroids = gdf.geometry.centroid
        xs = centroids.x.values
        ys = centroids.y.values

        fig, ax = plt.subplots(1, 1, figsize=(12, 10))

        # Plot base geometry (polygons if present)
        try:
            gdf.plot(ax=ax, color='lightgray', edgecolor='gray', linewidth=0.5)
        except Exception:
            pass

        ax.scatter(xs, ys, s=sizes, c='steelblue', alpha=0.7, edgecolors='navy', linewidth=0.5)
        ax.set_title(f"Graduated Symbols — {size_field}", fontsize=14, fontweight='bold')
        ax.set_axis_off()

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close(fig)

        logger.info(f"Graduated symbols map -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Graduated symbols plot failed: {e}")
        raise


# ==============================================================================
# Interactive web map
# ==============================================================================

def create_web_map(
    gdf: gpd.GeoDataFrame,
    fields: List[str],
    center: Optional[tuple] = None,
    zoom: int = 12,
    tiles: str = 'OpenStreetMap'
) -> str:
    """
    Create an interactive web map (HTML) using folium.

    Args:
        gdf: Input GeoDataFrame.
        fields: List of fields to include in popups.
        center: Map centre as (lat, lon). If None, auto-calculated from data.
        zoom: Initial zoom level.
        tiles: Tile provider name (e.g. 'OpenStreetMap', 'Stamen Terrain').

    Returns:
        Path to the generated HTML file.
    """
    try:
        import folium
        import json

        # Reproject to EPSG:4326 for web map
        if gdf.crs and str(gdf.crs) != 'EPSG:4326':
            gdf_web = gdf.to_crs(epsg=4326)
        else:
            gdf_web = gdf.copy()

        # Determine centre
        if center is None:
            bounds = gdf_web.total_bounds
            center_lat = (bounds[1] + bounds[3]) / 2
            center_lon = (bounds[0] + bounds[2]) / 2
            center = (center_lat, center_lon)

        m = folium.Map(location=center, zoom_start=zoom, tiles=tiles)

        # Add GeoJSON layer
        geojson_str = gdf_web.to_json()
        geojson_data = json.loads(geojson_str)

        # Build popup fields
        valid_fields = [f for f in fields if f in gdf_web.columns]

        folium.GeoJson(
            geojson_data,
            name='Layer',
            tooltip=folium.GeoJsonTooltip(fields=valid_fields) if valid_fields else None,
        ).add_to(m)

        # Add layer control
        folium.LayerControl().add_to(m)

        # Save HTML
        output_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), 'web_map_output.html'
        )
        m.save(output_path)

        logger.info(f"Web map -> {output_path}")
        return output_path

    except ImportError:
        logger.error("folium is required for web map generation")
        raise
    except Exception as e:
        logger.error(f"Web map creation failed: {e}")
        raise


# ==============================================================================
# Value classification
# ==============================================================================

def classify_values(
    values: Union[list, np.ndarray, pd.Series],
    method: str = 'natural_breaks',
    k: int = 5
) -> list:
    """
    Classify numeric values into bins.

    Args:
        values: Input numeric values.
        method: Classification method — 'natural_breaks', 'quantiles',
                'equal_interval', 'std_mean'.
        k: Number of classes.

    Returns:
        List of class break values.
    """
    try:
        import mapclassify

        arr = np.array(values, dtype=float)
        arr = arr[~np.isnan(arr)]

        method_map = {
            'natural_breaks': mapclassify.NaturalBreaks,
            'quantiles': mapclassify.Quantiles,
            'equal_interval': mapclassify.EqualInterval,
            'std_mean': mapclassify.StdMean,
        }

        classifier_cls = method_map.get(method)
        if classifier_cls is None:
            raise ValueError(f"Unknown method: {method}")

        if method == 'std_mean':
            classifier = classifier_cls(arr)
        else:
            classifier = classifier_cls(arr, k=k)

        breaks = classifier.bins.tolist()

        logger.info(f"Classification ({method}, k={k}): breaks={breaks}")
        return breaks

    except ImportError:
        logger.warning(
            "mapclassify not installed; falling back to quantile classification"
        )
        arr = np.array(values, dtype=float)
        arr = arr[~np.isnan(arr)]
        percentiles = np.linspace(0, 100, k + 1)[1:]
        return [float(np.percentile(arr, p)) for p in percentiles]

    except Exception as e:
        logger.error(f"Classification failed: {e}")
        raise


# ==============================================================================
# Heatmap
# ==============================================================================

def create_heatmap(
    gdf: gpd.GeoDataFrame,
    output_path: str,
    resolution: int = 100
) -> str:
    """
    Generate a kernel density heatmap from point features.

    Args:
        gdf: Input point GeoDataFrame.
        output_path: Output image path.
        resolution: Grid resolution for the density surface.

    Returns:
        Output image file path.
    """
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from scipy.stats import gaussian_kde

        centroids = gdf.geometry.centroid
        xs = centroids.x.values.astype(float)
        ys = centroids.y.values.astype(float)

        if len(xs) < 2:
            raise ValueError("Need at least 2 points for KDE heatmap")

        # KDE
        xy = np.vstack([xs, ys])
        kde = gaussian_kde(xy)

        # Create grid
        x_min, x_max = xs.min(), xs.max()
        y_min, y_max = ys.min(), ys.max()
        x_grid = np.linspace(x_min, x_max, resolution)
        y_grid = np.linspace(y_min, y_max, resolution)
        xx, yy = np.meshgrid(x_grid, y_grid)

        positions = np.vstack([xx.ravel(), yy.ravel()])
        density = kde(positions).reshape(xx.shape)

        fig, ax = plt.subplots(1, 1, figsize=(12, 10))
        ax.imshow(
            density, extent=[x_min, x_max, y_min, y_max],
            origin='lower', cmap='hot', aspect='auto'
        )
        ax.set_title('Kernel Density Heatmap', fontsize=14, fontweight='bold')

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close(fig)

        logger.info(f"Heatmap -> {output_path}")
        return output_path

    except Exception as e:
        logger.error(f"Heatmap creation failed: {e}")
        raise
