# 遥感分类工作流 — 土地利用分类算法

> 从 `分类算法enhanced/` 提炼的完整分类工作流。
> 支持 RGB 三波段遥感影像的图斑级分类，集成监督/非监督/规则三种策略。

---

## 1. 系统架构

```
遥感影像(.tif) + 图斑矢量(.shp)
        │
        ▼
   特征提取（26维）
        │
   ┌────┼────┐
   ▼    ▼    ▼
 K-means  RandomForest  规则分类
 非监督     监督         fallback
   │    │    │
   └────┼────┘
        ▼
   精度评估 + 结果导出(.shp)
```

---

## 2. 特征提取

### 2.1 基本统计特征（9维）

从 RGB 三波段掩膜裁剪后的像素统计：

| 维度 | 特征 | 计算方法 |
|------|------|----------|
| 1-3 | R/G/B 均值 | `np.mean(red_band)`, `np.mean(green_band)`, `np.mean(blue_band)` |
| 4-6 | R/G/B 标准差 | `np.std(red_band)`, `np.std(green_band)`, `np.std(blue_band)` |
| 7-9 | R/G/B 中位数 | `np.median(red_band)`, `np.median(green_band)`, `np.median(blue_band)` |

### 2.2 比值特征（6维）

| 维度 | 特征 | 公式 |
|------|------|------|
| 10 | R/G 比值 | `mean(R) / (mean(G) + ε)` |
| 11 | R/B 比值 | `mean(R) / (mean(B) + ε)` |
| 12 | G/B 比值 | `mean(G) / (mean(B) + ε)` |
| 13 | NDI_RG | `(mean(R) - mean(G)) / (mean(R) + mean(G) + ε)` |
| 14 | NDI_RB | `(mean(R) - mean(B)) / (mean(R) + mean(B) + ε)` |
| 15 | NDI_GB | `(mean(G) - mean(B)) / (mean(G) + mean(B) + ε)` |

### 2.3 纹理与色彩特征（11维）

| 维度 | 特征 | 说明 |
|------|------|------|
| 16-18 | R/G/B 纹理（std） | 像素标准差作为纹理代理 |
| 19 | 亮度 | `(mean(R) + mean(G) + mean(B)) / 3` |
| 20 | 饱和度 | `(max - min) / (max + ε)` |
| 21-23 | R/G/B 偏度 | `scipy.stats.skew(band.flatten())` |
| 24-26 | R/G/B 峰度 | `scipy.stats.kurtosis(band.flatten())` |

> **注意**：实际为26维特征向量（9+6+11=26维）。
> ε = 1e-10 防止除零错误。

### 2.4 特征提取代码模式

```python
import rasterio
from rasterio.mask import mask
import numpy as np
from scipy import stats

def extract_rgb_features(image_path, shp_path):
    sf = shapefile.Reader(shp_path)
    shapes = [sf.shape(i) for i in range(len(sf.shapes()))]
    
    with rasterio.open(image_path) as src:
        features_list = []
        valid_indices = []
        
        for i, shape in enumerate(shapes):
            geom = [{'type': 'Polygon', 'coordinates': [shape.points]}]
            
            # Mask raster by polygon
            out_image, _ = mask(src, geom, crop=True, all_touched=True, filled=False)
            
            red_band, green_band, blue_band = out_image[0], out_image[1], out_image[2]
            features = calculate_comprehensive_rgb_features(red_band, green_band, blue_band)
            
            features_list.append(features)
            valid_indices.append(i)
    
    return np.array(features_list), valid_indices
```

---

## 3. K-means 非监督分类

### 3.1 训练流程

```python
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA

def train_kmeans(features, n_clusters=4, use_pca=True):
    # Step 1: Standardize features
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)
    
    # Step 2: PCA dimensionality reduction (if features > 10D)
    if use_pca and features_scaled.shape[1] > 10:
        pca = PCA(n_components=0.95)  # Retain 95% variance
        features_reduced = pca.fit_transform(features_scaled)
    
    # Step 3: Train K-means
    model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    model.fit(features_reduced)
    
    # Step 4: Evaluate clustering quality
    silhouette = silhouette_score(features_reduced, model.labels_)
    calinski = calinski_harabasz_score(features_reduced, model.labels_)
    
    return model, scaler, pca
```

### 3.2 聚类结果解释

基于特征均值自动判读土地类型：

```python
def classify_land_type(feature_means):
    red_mean, green_mean, blue_mean = feature_means[0], feature_means[3], feature_means[6]
    brightness = (red_mean + green_mean + blue_mean) / 3
    ndi_rg = (red_mean - green_mean) / (red_mean + green_mean + 1e-10)
    
    if brightness > 2000 and saturation < 0.3 and ndi_rg < 0.1:
        return "裸地", 0.85
    elif brightness > 1500 and saturation > 0.4:
        return "撂荒地块", 0.82
    elif green_mean > red_mean and ndi_rg < -0.1:
        return "植被覆盖", 0.88
    elif red_mean > green_mean and texture_red > 500:
        return "建设用地", 0.80
    else:
        return "其他", 0.70
```

---

## 4. RandomForest 监督分类

```python
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

def train_random_forest(features, labels, n_estimators=100, max_depth=10):
    X_train, X_test, y_train, y_test = train_test_split(
        features, labels, test_size=0.2, random_state=42
    )
    
    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=42
    )
    model.fit(X_train, y_train)
    
    # Cross-validation
    cv_scores = cross_val_score(model, features, labels, cv=5)
    return model, cv_scores
```

---

## 5. 规则分类 Fallback

当 scikit-learn 不可用时，使用基于规则的 fallback：

```python
def rule_based_classification(features):
    labels = []
    for feature in features:
        red_mean, green_mean, blue_mean = feature[0], feature[3], feature[6]
        
        if green_mean > red_mean and green_mean > blue_mean:
            labels.append("植被")
        elif red_mean > green_mean and red_mean > blue_mean:
            labels.append("裸地")
        else:
            labels.append("其他")
    return labels
```

---

## 6. 精度评估

### 6.1 评估指标

| 指标 | 说明 | 阈值要求 |
|------|------|----------|
| Accuracy（准确率） | 整体分类正确率 | ≥ 85% |
| Recall（召回率） | 各类别加权召回 | ≥ 80% |
| Kappa 系数 | 排除偶然一致性 | ≥ 0.75 |
| Silhouette Score | 聚类内聚度 | > 0.3 良好 |
| Calinski-Harabasz | 聚类间分离度 | 越大越好 |

### 6.2 混淆矩阵计算

```python
from sklearn.metrics import confusion_matrix, accuracy_score, cohen_kappa_score

def evaluate_accuracy(true_labels, predicted_labels):
    accuracy = accuracy_score(true_labels, predicted_labels)
    kappa = cohen_kappa_score(true_labels, predicted_labels)
    cm = confusion_matrix(true_labels, predicted_labels)
    
    # Per-class precision and recall
    unique_labels = np.unique(np.concatenate([true_labels, predicted_labels]))
    for label in unique_labels:
        tp = np.sum((true_labels == label) & (predicted_labels == label))
        fp = np.sum((true_labels != label) & (predicted_labels == label))
        fn = np.sum((true_labels == label) & (predicted_labels != label))
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    
    return accuracy, kappa, cm
```

---

## 7. 模型持久化

```python
import pickle

def save_model(model, scaler, pca, cluster_analysis, path):
    model_data = {
        'model': model,
        'scaler': scaler,
        'pca': pca,
        'cluster_analysis': cluster_analysis,
    }
    with open(path, 'wb') as f:
        pickle.dump(model_data, f)

def load_model(path):
    with open(path, 'rb') as f:
        model_data = pickle.load(f)
    return model_data['model'], model_data['scaler'], model_data.get('pca')
```

---

## 8. 结果导出

```python
# Export classification results to Shapefile
w = shapefile.Writer(output_path, shapeType=sf.shapeType)

# Copy original fields
for field in sf.fields:
    if field[0] != 'DeletionFlag':
        w.field(*field)

# Add classification fields
w.field('分类状态', 'C', 50)
w.field('置信度', 'N', decimal=4)

# Write records with labels
for i in range(len(sf.records())):
    record = sf.record(i)
    if i in valid_indices:
        record.extend([land_type, confidence])
    else:
        record.extend(['未分类', 0.0])
    w.record(*record)
    w.shape(sf.shape(i))

w.close()
```
