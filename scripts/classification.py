#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Remote sensing classification module.

Provides:
- Basic feature extraction (NDVI, NDWI, NDBI + band means)
- Enhanced 26-dim RGB feature extraction (stats, ratios, texture)
- Random Forest supervised classification
- KMeans unsupervised classification with StandardScaler + PCA
- Accuracy evaluation (confusion matrix, Kappa, precision, recall, F1)
"""

import logging
import warnings
from typing import Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)
warnings.filterwarnings('ignore')

# Optional imports with graceful fallback
try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA
    from sklearn.metrics import (
        confusion_matrix, accuracy_score, cohen_kappa_score,
        precision_score, recall_score, f1_score,
        silhouette_score, calinski_harabasz_score
    )
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("scikit-learn not installed; classification functions unavailable")

try:
    import rasterio
    from rasterio.mask import mask as rasterio_mask
    RASTERIO_AVAILABLE = True
except ImportError:
    RASTERIO_AVAILABLE = False
    logger.warning("rasterio not installed; feature extraction unavailable")

try:
    from scipy import stats as scipy_stats
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False


# ==============================================================================
# Basic feature extraction (multi-band: NDVI, NDWI, NDBI + band means)
# ==============================================================================

def extract_features_basic(
    raster_path: str,
    polygon,
    bands: int = 4
) -> Optional[Dict]:
    """
    Extract basic spectral features from a multi-band raster for a polygon.
    Computes NDVI, NDWI, NDBI indices and per-band mean values (7 features).

    Assumes band order: B1=Blue, B2=Green, B3=Red, B4=NIR (Landsat-like).

    Args:
        raster_path: Path to the raster file (.tif).
        polygon: Shapely polygon geometry.
        bands: Number of bands to read (default 4).

    Returns:
        Dict with feature values, or None on failure.
    """
    if not RASTERIO_AVAILABLE:
        logger.error("rasterio is required for feature extraction")
        return None

    try:
        import fiona
        from shapely.geometry import mapping

        geom = [mapping(polygon)]

        with rasterio.open(raster_path) as src:
            out_image, _ = rasterio_mask(src, geom, crop=True, all_touched=True)

            if out_image.size == 0:
                return None

            # Read bands (1-indexed in rasterio)
            band_data = {}
            for i in range(1, min(bands + 1, src.count + 1)):
                band_data[i] = out_image[i - 1].astype(float)
                # Mask nodata
                nodata = src.nodata
                if nodata is not None:
                    band_data[i][band_data[i] == nodata] = np.nan

            blue = band_data.get(1, np.array([0]))
            green = band_data.get(2, np.array([0]))
            red = band_data.get(3, np.array([0]))
            nir = band_data.get(4, red)  # fallback if only 3 bands

            eps = 1e-10  # avoid division by zero

            ndvi = np.nanmean((nir - red) / (nir + red + eps))
            ndwi = np.nanmean((green - nir) / (green + nir + eps))
            ndbi = np.nanmean((red - nir) / (red + nir + eps))

            return {
                'band_blue_mean': float(np.nanmean(blue)),
                'band_green_mean': float(np.nanmean(green)),
                'band_red_mean': float(np.nanmean(red)),
                'band_nir_mean': float(np.nanmean(nir)),
                'ndvi': float(ndvi),
                'ndwi': float(ndwi),
                'ndbi': float(ndbi),
            }

    except Exception as e:
        logger.debug(f"Basic feature extraction failed: {e}")
        return None


# ==============================================================================
# Enhanced 26-dim RGB feature extraction
# ==============================================================================

def extract_features_enhanced(
    raster_path: str,
    polygon
) -> Optional[np.ndarray]:
    """
    Extract 26-dimensional RGB features from a raster for a polygon.

    Feature breakdown (26 dims):
    - Per-band stats (9): mean, std, median for R, G, B
    - Band ratios (3): R/G, R/B, G/B
    - Normalized difference indices (3): NDI_RG, NDI_RB, NDI_GB
    - Texture / std (3): per-band standard deviation
    - Brightness (1): mean of RGB means
    - Saturation (1): (max - min) / max
    - Skewness + Kurtosis (6): per-band higher-order statistics

    Args:
        raster_path: Path to the raster file (.tif).
        polygon: Shapely polygon geometry.

    Returns:
        1-D numpy array of 26 features, or None on failure.
    """
    if not RASTERIO_AVAILABLE:
        logger.error("rasterio is required for feature extraction")
        return None

    try:
        from shapely.geometry import mapping
        geom = [mapping(polygon)]

        with rasterio.open(raster_path) as src:
            if src.count < 3:
                logger.warning(f"Raster has {src.count} bands, need >= 3")
                return None

            out_image, _ = rasterio_mask(
                src, geom, crop=True, all_touched=True, filled=False
            )

            if out_image.size == 0:
                return None

            red_band = out_image[0].flatten().astype(float)
            green_band = out_image[1].flatten().astype(float)
            blue_band = out_image[2].flatten().astype(float)

            # Remove nodata / nan
            if src.nodata is not None:
                red_band = red_band[red_band != src.nodata]
                green_band = green_band[green_band != src.nodata]
                blue_band = blue_band[blue_band != src.nodata]

            if len(red_band) == 0:
                return None

            eps = 1e-10

            # Basic stats (9 dims)
            r_mean, r_std, r_med = np.mean(red_band), np.std(red_band), np.median(red_band)
            g_mean, g_std, g_med = np.mean(green_band), np.std(green_band), np.median(green_band)
            b_mean, b_std, b_med = np.mean(blue_band), np.std(blue_band), np.median(blue_band)

            # Band ratios (3 dims)
            rg_ratio = r_mean / (g_mean + eps)
            rb_ratio = r_mean / (b_mean + eps)
            gb_ratio = g_mean / (b_mean + eps)

            # Normalized difference indices (3 dims)
            ndi_rg = (r_mean - g_mean) / (r_mean + g_mean + eps)
            ndi_rb = (r_mean - b_mean) / (r_mean + b_mean + eps)
            ndi_gb = (g_mean - b_mean) / (g_mean + b_mean + eps)

            # Texture (3 dims) — same as std, kept for semantic clarity
            texture_r, texture_g, texture_b = r_std, g_std, b_std

            # Brightness (1 dim)
            brightness = (r_mean + g_mean + b_mean) / 3.0

            # Saturation (1 dim)
            max_val = max(r_mean, g_mean, b_mean)
            min_val = min(r_mean, g_mean, b_mean)
            saturation = (max_val - min_val) / (max_val + eps) if max_val > 0 else 0.0

            # Skewness + Kurtosis (6 dims)
            if SCIPY_AVAILABLE:
                r_skew = scipy_stats.skew(red_band)
                g_skew = scipy_stats.skew(green_band)
                b_skew = scipy_stats.skew(blue_band)
                r_kurt = scipy_stats.kurtosis(red_band)
                g_kurt = scipy_stats.kurtosis(green_band)
                b_kurt = scipy_stats.kurtosis(blue_band)
            else:
                r_skew = g_skew = b_skew = 0.0
                r_kurt = g_kurt = b_kurt = 0.0

            features = np.array([
                r_mean, r_std, r_med,
                g_mean, g_std, g_med,
                b_mean, b_std, b_med,
                rg_ratio, rb_ratio, gb_ratio,
                ndi_rg, ndi_rb, ndi_gb,
                texture_r, texture_g, texture_b,
                brightness, saturation,
                r_skew, g_skew, b_skew, r_kurt, g_kurt, b_kurt
            ], dtype=float)

            return features

    except Exception as e:
        logger.debug(f"Enhanced feature extraction failed: {e}")
        return None


# ==============================================================================
# Random Forest supervised classification
# ==============================================================================

def classify_random_forest(
    features_df: np.ndarray,
    labels: np.ndarray,
    n_estimators: int = 100,
    max_depth: int = 10
):
    """
    Train a Random Forest classifier.

    Args:
        features_df: 2-D feature matrix (n_samples, n_features).
        labels: 1-D label array.
        n_estimators: Number of trees.
        max_depth: Maximum tree depth.

    Returns:
        Trained RandomForestClassifier model, or None if sklearn unavailable.
    """
    if not SKLEARN_AVAILABLE:
        logger.error("scikit-learn is required for classification")
        return None

    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=42
    )
    model.fit(features_df, labels)
    logger.info(f"Random Forest trained: {n_estimators} trees, depth={max_depth}")
    return model


# ==============================================================================
# KMeans unsupervised classification
# ==============================================================================

def classify_kmeans(
    features_df: np.ndarray,
    n_clusters: int = 4,
    use_pca: bool = True,
    pca_variance: float = 0.95
) -> Dict:
    """
    Run KMeans clustering with StandardScaler + optional PCA.

    Args:
        features_df: 2-D feature matrix.
        n_clusters: Number of clusters.
        use_pca: Whether to apply PCA dimensionality reduction.
        pca_variance: PCA variance ratio to retain (default 0.95).

    Returns:
        Dictionary with keys: model, scaler, pca, labels, silhouette_score,
        calinski_harabasz_score, n_clusters.
    """
    if not SKLEARN_AVAILABLE:
        logger.error("scikit-learn is required for classification")
        return {'success': False, 'error': 'scikit-learn not available'}

    # Handle NaN / Inf
    features_clean = np.nan_to_num(features_df, nan=0.0, posinf=1.0, neginf=-1.0)

    # Standardize
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features_clean)

    # PCA (optional)
    pca = None
    features_reduced = features_scaled
    if use_pca and features_scaled.shape[1] > 10:
        pca = PCA(n_components=pca_variance)
        features_reduced = pca.fit_transform(features_scaled)
        logger.info(f"PCA: {features_scaled.shape[1]} -> {features_reduced.shape[1]} dims")

    # KMeans
    model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    model.fit(features_reduced)
    labels = model.labels_

    # Metrics
    sil_score = silhouette_score(features_reduced, labels)
    ch_score = calinski_harabasz_score(features_reduced, labels)

    logger.info(f"KMeans: {n_clusters} clusters, silhouette={sil_score:.4f}, "
                f"CH={ch_score:.4f}")

    return {
        'success': True,
        'model': model,
        'scaler': scaler,
        'pca': pca,
        'labels': labels,
        'silhouette_score': sil_score,
        'calinski_harabasz_score': ch_score,
        'n_clusters': n_clusters,
    }


# ==============================================================================
# Accuracy evaluation
# ==============================================================================

def evaluate_accuracy(
    y_true: np.ndarray,
    y_pred: np.ndarray
) -> Dict:
    """
    Evaluate classification accuracy with comprehensive metrics.

    Args:
        y_true: Ground truth labels.
        y_pred: Predicted labels.

    Returns:
        Dictionary with confusion_matrix, accuracy, kappa, precision,
        recall, f1 scores.
    """
    if not SKLEARN_AVAILABLE:
        return {'success': False, 'error': 'scikit-learn not available'}

    if len(y_true) == 0 or len(y_pred) == 0:
        return {'success': False, 'error': 'Empty label arrays'}

    try:
        cm = confusion_matrix(y_true, y_pred)
        accuracy = accuracy_score(y_true, y_pred)
        kappa = cohen_kappa_score(y_true, y_pred)
        precision = precision_score(y_true, y_pred, average='weighted', zero_division=0)
        recall = recall_score(y_true, y_pred, average='weighted', zero_division=0)
        f1 = f1_score(y_true, y_pred, average='weighted', zero_division=0)

        result = {
            'success': True,
            'confusion_matrix': cm,
            'accuracy': float(accuracy),
            'kappa': float(kappa),
            'precision': float(precision),
            'recall': float(recall),
            'f1_score': float(f1),
            'meets_requirements': accuracy >= 0.85 and recall >= 0.80,
        }

        logger.info(f"Accuracy={accuracy:.4f}, Kappa={kappa:.4f}, "
                     f"F1={f1:.4f}, meets_req={result['meets_requirements']}")

        return result

    except Exception as e:
        return {'success': False, 'error': str(e)}
