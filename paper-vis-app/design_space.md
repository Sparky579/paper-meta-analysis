# Paper Visualization Design Space

## Goal
To visually analyze the themes and evolution of visualization research papers, inspired by HCI literature review classifications (Empirical, Artefact, Methodological, Theoretical, Opinion).

## Data Source
- **Taxonomy**: `taxonomy.json` (Hierarchical structure of tags)
- **Papers**: `tagged_mapped_papers.json` (Papers with metadata and mapped tags)

## Design Principles
- **Multiple Views**: Separate interfaces for different analytical goals (Time, Semantics, Relations).
- **Interactive**: Filtering, zooming, and details-on-demand.
- **Thematic**: Aligned with the HCI contribution types where possible.

## Proposed Visualization Views

### 1. Temporal Evolution (Empirical & Trends)
*Focus: Frequency distributions and trends over time.*
- **Visual Encoding**: Stacked Area Chart or Streamgraph.
- **X-Axis**: Time (Year).
- **Y-Axis**: Count of papers or relative frequency.
- **Color**: Tag Categories (e.g., "Visual Paradigms", "Data Characteristics").
- **Interaction**: Filter by specific tags to see their rise/fall (e.g., "How has 'Deep Learning' usage changed?").
- **Insight**: "In the past 10 years, X method has grown while Y has declined."

### 2. Taxonomy & Design Space (Artefact)
*Focus: Classification systems and design patterns.*
- **Visual Encoding**: Sunburst Diagram or Icicle Plot.
- **Structure**: Hierarchical representation of `taxonomy.json`.
- **Size**: Number of papers containing each tag.
- **Interaction**: Click to zoom into sub-categories. Hover to see examples.
- **Insight**: "Identify the most populated areas of the design space and the gaps (underexplored areas)."

### 3. Co-occurrence Network (Relations & Patterns)
*Focus: Variable relationships and design patterns.*
- **Visual Encoding**: Node-Link Diagram (Force-Directed).
- **Nodes**: Tags.
- **Edges**: Co-occurrence in the same paper.
- **Weight**: Frequency of co-occurrence.
- **Clusters**: Communities of related tags (e.g., "Game strategies" + "User Engagement").
- **Insight**: "Strategy A is usually used with Strategy B."

### 4. Semantic Topic Map (Theoretical & Concepts)
*Focus: Concept definition and theoretical clusters.*
- **Visual Encoding**: Scatterplot (Dimensionality Reduction: t-SNE or UMAP) of paper embeddings (from abstracts).
- **Color**: Dominant Tag or Category.
- **Interaction**: Lasso select to view common keywords/themes in a cluster.
- **Insight**: "Clusters of papers defining 'Mixed Reality' vs 'Augmented Reality'."

## Implementation Stack
- **Framework**: React + Vite
- **Visualization**: D3.js (for custom layouts) or Recharts/Nivo (for standard charts).
- **Data Processing**: Python scripts to pre-process JSON into suitable formats (e.g., node-link lists, time-series arrays).

## Directory Structure
```
paper-vis-app/
├── public/
│   ├── data/ (Processed JSONs)
├── src/
│   ├── components/ (Vis Components)
│   ├── utils/ (Data processing)
│   ├── App.jsx
├── scripts/ (Python preprocessing)
├── README.md
└── package.json
```
